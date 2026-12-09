extends Node
## Global signal hub for decoupled communication between systems.
## Only cross-system events belong here; local events stay on their nodes.
## Add signals as systems appear (keep them documented and typed).

## Emitted when the developer mode is toggled on/off.
@warning_ignore("unused_signal")
signal dev_mode_changed(enabled: bool)
