# Security policy

## Supported version

Security fixes are applied to the latest version on the default branch.

## Reporting a vulnerability

Do not open a public issue for a suspected vulnerability. Contact the
repository owner privately through GitHub Security Advisories or the contact
method listed on the repository profile. Include reproduction steps, impact,
and any suggested mitigation. Acknowledgement is targeted within seven days.

## Deployment notes

Keep `.env`, Streamlit secrets, API keys, Redis URLs, and Sentry DSNs out of
source control. When SSO headers are enabled, deploy behind a trusted proxy
that removes client-supplied identity headers before injecting its own.
