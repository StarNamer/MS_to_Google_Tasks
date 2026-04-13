# Microsoft To-Do to Google Tasks Sync

This Python script performs a one-way synchronization of your tasks, checklist items (sub-tasks), list groupings, and due dates from Microsoft To-Do to Google Tasks.

## Setup Instructions

### 1. Install Dependencies
Ensure you have Python 3.8+ installed. Navigate to this directory in your terminal and run:
```bash
pip install -r requirements.txt
```

### 2. Configure Google Tasks API
1. Go to the [Google Cloud Console](https://console.cloud.google.com/).
2. Create a new project (e.g., "Tasks Sync Project").
3. Navigate to **APIs & Services** > **Library**, search for **Google Tasks API**, and **Enable** it.
4. Navigate to **APIs & Services** > **OAuth consent screen** and configure it for **Desktop App** (you can leave most fields blank or default).
5. Navigate to **APIs & Services** > **Credentials**.
6. Click **Create Credentials** > **OAuth client ID**. Choose **Desktop app**.
7. Keep the given name or change it. Click **Create**.
8. Download the JSON file from the dialog popup.
9. Rename the downloaded file to `credentials.json` and place it in the same directory as this README block (`C:\Users\derek\.gemini\antigravity\scratch\ms_to_google_tasks`).

### 3. Configure Microsoft Graph API
1. Go to the [Microsoft Entra admin center](https://entra.microsoft.com/) as an administrator or with an account that can register applications.
2. Under **Applications**, go to **App registrations** > **New registration**.
3. Name it (e.g., "Tasks Sync App").
4. Under **Supported account types**, select "Accounts in any organizational directory and personal Microsoft accounts" (this allows personal MSA outlook accounts).
5. Under **Redirect URI**, choose "Public client/native (mobile & desktop)" and set it to `http://localhost`.
6. Click **Register**.
7. Save the **Application (client) ID** and **Directory (tenant) ID**. You will be prompted for these when you run the script.
8. Go to **API permissions**. Click **Add a permission** > **Microsoft Graph** > **Delegated permissions**.
9. Search for and check `Tasks.ReadWrite`.
10. Click **Add permissions**. (Optionally, grant admin consent).

## Running the Sync
Open your terminal in this directory and execute:
```bash
python main.py
```

The script will prompt you for your Microsoft Client ID and Tenant ID.
It will then open browser windows to log you into both Google and Microsoft to obtain access. 

## How It Works
- The script uses a tracker file (`sync_tracking.json`) to remember which lists, tasks, and sub-tasks have already been duplicated.
- If you run the script multiple times, it will only create *newly* added Microsoft tasks inside Google Tasks.
- If you wish to start completely fresh and duplicate everything again, simply delete `sync_tracking.json` and optionally remove the lists from Google Tasks inside your browser first.
