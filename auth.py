"""Google sign-in restricted to one company's Workspace accounts."""
import streamlit as st

ALLOWED_DOMAIN = "sedemac.com"


def is_allowed(user) -> bool:
    """True only for a verified Google Workspace account of ALLOWED_DOMAIN."""
    email = str(user.get("email") or "").strip().lower()
    return (
        email.endswith("@" + ALLOWED_DOMAIN)
        and user.get("email_verified") is True
        # "hd" is set by Google only for accounts managed by that Workspace.
        and str(user.get("hd") or "").lower() == ALLOWED_DOMAIN
    )


def current_user() -> dict:
    return st.user.to_dict()


def auth_configured() -> bool:
    try:
        return "auth" in st.secrets
    except FileNotFoundError:  # no secrets.toml
        return False


def require_login() -> dict:
    """Return the signed-in user, or show the login page and stop the script."""
    user = current_user()
    signed_in = bool(user.get("is_logged_in"))
    if signed_in and is_allowed(user):
        return user

    _, middle, _ = st.columns([1, 2, 1])
    with middle, st.container(border=True):
        st.title("SEDEMAC Login")
        if signed_in:
            st.error(
                f"{user.get('email', 'This account')} does not have access. "
                f"Please use your @{ALLOWED_DOMAIN} account."
            )
            st.button("Use another account", on_click=st.logout, width="stretch")
        elif not auth_configured():
            st.warning("Sign-in is not set up yet. See README.md.")
        else:
            st.write(f"Sign in with your @{ALLOWED_DOMAIN} email to continue.")
            st.button(
                "Sign in with Google", type="primary", on_click=st.login, width="stretch"
            )
    st.stop()
