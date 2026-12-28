# SEDEMAC Streamlit app with login

Only verified `@sedemac.com` Google Workspace accounts can get in.

## Set up Google sign-in (once)

1. In https://console.cloud.google.com, create or pick a project under the sedemac.com organization.
2. Configure the OAuth consent screen with audience **Internal**.
3. Create an OAuth client ID of type **Web application**, with this authorized redirect URI:
   `http://localhost:8501/oauth2callback`
4. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill in the client ID and secret.
5. Set `cookie_secret` to the output of `python -c "import secrets; print(secrets.token_hex(32))"`.

When deploying, add `https://<your-host>/oauth2callback` to the OAuth client and use it as `redirect_uri`.

## Run

    .venv\Scripts\python -m pip install -r requirements.txt
    .venv\Scripts\python -m streamlit run app.py

## Test

    .venv\Scripts\python -m unittest discover tests

If you add more Streamlit pages, call `require_login()` at the top of each one.

## Deploy with approval by invitation (Streamlit Community Cloud)

Access needs both: an invitation from the app owner, and a verified `@sedemac.com` Google sign-in.

1. Push the app to a **private** GitHub repository that you administer. Never include `.streamlit/secrets.toml`.
2. At https://share.streamlit.io, click **Create app**, choose the repository and `app.py`, and pick a URL.
   In **Advanced settings**, select Python 3.11 and paste your `secrets.toml` contents into **Secrets**, with
   `redirect_uri = "https://<your-app>.streamlit.app/oauth2callback"` and a new `cookie_secret`.
3. Add that same redirect URI to the Google OAuth client.
4. In **App settings > Sharing**, confirm that **Only specific people can view this app** is selected.

| Task | How |
|---|---|
| Approve someone | **Share** (upper right) > enter their email > **Invite** |
| Remove someone | **Share** > click the close icon next to their name |

Limits:

- One private app at a time.
- Invitations are per email address. People ask you for access outside the app.
- Anyone with developer access to the app can invite viewers or make it public. If it is made public,
  invitations no longer apply and every verified `@sedemac.com` account can get in.
- Apps are hosted in the United States.

Sharing docs: https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app
