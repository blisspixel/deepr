# Missing expert names in the CLI

An explicit expert name that cannot be resolved is a command input error.
Use Click exit code 2, the existing convention for status, graph and delete.
Send one error and the list and local creation commands to stderr. Keep stdout
available for machine-readable output. Show a fixed example name so a pasted
hint cannot execute shell syntax copied from an untrusted name.

Each command keeps its own lookup, migration, storage and admission rules.
The shared error applies only once a lookup reports a missing expert. A
missing artifact in an existing profile, a denied operation, a cancelled
prompt and a failed item in a batch retain their own handling. No lookup
failure should create a profile, contact a provider or retry a paid action.

Exercise the public commands against an empty store. Include the installed
base wheel on Windows and macOS so optional document packages cannot mask
a failure before the lookup. The roster check also verifies that a missing
name prevents changes to every other requested profile.
