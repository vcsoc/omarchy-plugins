# Security

Please report suspected vulnerabilities privately to the repository maintainer.
Do not include passwords, PAM responses, biometric data, or full session logs
in a public report.

## Trust boundary

This plugin runs inside Omarchy's shell as the logged-in user. It delegates
credential checks to Omarchy's PAM profiles and session locking to
`WlSessionLock`. It does not require root, modify PAM configuration, access the
network, or persist credentials.

Only install reviewed versions from a trusted source. A malicious shell plugin
runs with the same file and process access as your user account.
