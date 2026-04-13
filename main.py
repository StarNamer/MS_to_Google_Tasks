import os
import json
import asyncio
from datetime import datetime
from azure.identity import InteractiveBrowserCredential
from msgraph import GraphServiceClient
from googleapiclient.discovery import build
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials

# Constants
TRACKING_FILE = "sync_tracking.json"
GOOGLE_CREDENTIALS_FILE = "credentials.json"
GOOGLE_TOKEN_FILE = "token.json"
GOOGLE_SCOPES = ["https://www.googleapis.com/auth/tasks"]
MS_SCOPES = ["Tasks.ReadWrite"]

def load_tracking_db():
    if os.path.exists(TRACKING_FILE):
        with open(TRACKING_FILE, "r") as f:
            return json.load(f)
    return {"lists": {}, "tasks": {}, "subtasks": {}}
    
def save_tracking_db(db):
    with open(TRACKING_FILE, "w") as f:
        json.dump(db, f, indent=4)

def get_google_tasks_service():
    creds = None
    if os.path.exists(GOOGLE_TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(GOOGLE_TOKEN_FILE, GOOGLE_SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(GOOGLE_CREDENTIALS_FILE, GOOGLE_SCOPES)
            creds = flow.run_local_server(port=0)
        with open(GOOGLE_TOKEN_FILE, "w") as token:
            token.write(creds.to_json())
    return build("tasks", "v1", credentials=creds)

async def main():
    print("Initializing sync...")
    db = load_tracking_db()
    
    # 1. Google Setup
    print("--- Configuring Google Tasks ---")
    if not os.path.exists(GOOGLE_CREDENTIALS_FILE):
        print(f"ERROR: Cannot find {GOOGLE_CREDENTIALS_FILE}.")
        print("Please follow the README to download it from Google Cloud Console.")
        return
    google_service = get_google_tasks_service()
    print("Google Tasks connected.")
    
    # 2. Microsoft Setup
    print("\n--- Configuring Microsoft To-Do ---")
    ms_client_id = input("Enter Microsoft Entra Client ID: ").strip()
    ms_tenant_id = input("Enter Microsoft Entra Tenant ID: ").strip()
    
    if not ms_client_id or not ms_tenant_id:
        print("Client ID and Tenant ID are required. Exiting...")
        return
        
    credential = InteractiveBrowserCredential(client_id=ms_client_id, tenant_id=ms_tenant_id)
    graph_client = GraphServiceClient(credential, scopes=MS_SCOPES)
    print("Microsoft To-Do credentials loaded.")

    # 3. Fetching Lists
    print("\n--- Syncing Data ---")
    try:
        ms_lists_result = await graph_client.me.todo.lists.get()
        if not ms_lists_result or not ms_lists_result.value:
            print("No lists found in Microsoft To Do.")
            return
            
        for ms_list in ms_lists_result.value:
            list_name = ms_list.display_name
            ms_list_id = ms_list.id
            print(f"\nProcessing List: {list_name}")
            
            # Match or create Google List
            google_list_info = db["lists"].get(ms_list_id)
            if not google_list_info:
                print(f" -> Creating new list in Google Tasks...")
                g_list = google_service.tasklists().insert(body={"title": list_name}).execute()
                google_list_id = g_list["id"]
                db["lists"][ms_list_id] = {
                    "google_id": google_list_id,
                    "list_name": list_name
                }
                save_tracking_db(db)
            else:
                google_list_id = google_list_info["google_id"]
            
            # Fetch Tasks in list
            try:
                ms_tasks_result = await graph_client.me.todo.lists.by_todo_task_list_id(ms_list_id).tasks.get()
                if ms_tasks_result and ms_tasks_result.value:
                    for ms_task in ms_tasks_result.value:
                        ms_task_id = ms_task.id
                        title = ms_task.title

                       
                        google_task_info = db["tasks"].get(ms_task_id)
                        if google_task_info:
                            print(f"    - Skipping task: '{title}'")
                            google_task_id = google_task_info["google_id"]
                        else:
                            print(f"    - Migrating task: '{title}'")

                            g_task_body = {
                                "title": title,
                                "notes": ms_task.body.content if ms_task.body else ""
                            }
                            
                            # Handle Due Date
                            if ms_task.due_date_time and ms_task.due_date_time.date_time:
                                date_str = ms_task.due_date_time.date_time
                                if "." in date_str:
                                    date_str = date_str.split(".")[0]
                                date_str += ".000Z"
                                g_task_body["due"] = date_str
                                    
                            if ms_task.status == 'completed':
                                g_task_body["status"] = "completed"

                            g_task = google_service.tasks().insert(tasklist=google_list_id, body=g_task_body).execute()
                            google_task_id = g_task["id"]
                            db["tasks"][ms_task_id] = {
                                "google_id": google_task_id,
                                "task_title": title,
                                "list_name": list_name
                            }
                            save_tracking_db(db)
                        
                        # Fetch Subtasks (Checklist)
                        try:
                            ms_subtasks_req = graph_client.me.todo.lists.by_todo_task_list_id(ms_list_id).tasks.by_todo_task_id(ms_task_id).checklist_items
                            ms_subtasks_result = await ms_subtasks_req.get()
                            if ms_subtasks_result and ms_subtasks_result.value:
                                for ms_sub in ms_subtasks_result.value:
                                    ms_sub_id = ms_sub.id

                                    google_sub_info = db["subtasks"].get(ms_sub_id)
                                    if google_sub_info:
                                        print(f"      * Skipping subtask: '{ms_sub.display_name}'")
                                    else:
                                        print(f"      * Migrating subtask: '{ms_sub.display_name}'")

                                        g_sub_body = {
                                            "title": ms_sub.display_name
                                        }
                                        if ms_sub.is_checked:
                                            g_sub_body["status"] = "completed"
                                            
                                        g_sub = google_service.tasks().insert(tasklist=google_list_id, parent=google_task_id, body=g_sub_body).execute()
                                        db["subtasks"][ms_sub_id] = {
                                            "google_id": g_sub["id"],
                                            "subtask_title": ms_sub.display_name,
                                            "task_title": title,
                                            "list_name": list_name
                                        }
                                        save_tracking_db(db)

                        except Exception as e:
                            print(f"      [!] Error fetching subtasks for '{title}': {e}")
                            
            except Exception as e:
                print(f"    [!] Error fetching tasks for list '{list_name}': {e}")

    except Exception as e:
        print(f"Error communicating with Microsoft Graph API: {e}")

    print("\nSync completed successfully.")

if __name__ == "__main__":
    asyncio.run(main())
