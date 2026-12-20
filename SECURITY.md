# Security policy

## Supported versions

Security fixes go into the latest release on PyPI. Please upgrade to it before
reporting; older versions do not get backports.

## Reporting a vulnerability

Please do not open a public issue for a security problem.

Report it privately through GitHub: on this repository, open the **Security**
tab and choose **Report a vulnerability**
(<https://github.com/lperezmo/st-rsuite/security/advisories/new>). That opens
a private advisory only the maintainer can see.

Include what you can of: the st-rsuite and Streamlit versions, the widget
involved, and a minimal app that shows the problem.

## Scope

st-rsuite is a thin Streamlit wrapper around [RSuite](https://rsuitejs.com/).
In scope here: the Python package, the frontend glue under
`st_rsuite/frontend/src`, and the build and release workflows. A flaw in
RSuite, React or Streamlit themselves is best reported to that project; if it
is reachable through st-rsuite, a report here is welcome too so the pinned
version can be moved.
