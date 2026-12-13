CONFIG_TEMPLATE = '''{
    // To generate default config, delete config file and launch a game again

    // Global features toggle
    // Valid values: true/false (default: true)
    //
    // When set to false, it globally disables all features of this mod.
    "enabled": %(enabled)s,

    // Valid values: ["show-on-alt", "hide-on-alt", "always", "never"]
    // Default value: "hide-on-alt"
    //
    // Controls display of enemy vehicle names:
    // - "show-on-alt"  - visible only while ALT is pressed,
    // - "hide-on-alt"  - visible, hidden while ALT is pressed,
    // - "always"       - always visible,
    // - "never"        - never visible.
    "enemy-names": %(enemy-names)s,

    // Valid values: ["show-on-alt", "hide-on-alt", "always", "never"]
    // Default value: "show-on-alt"
    //
    // Controls display of ally vehicle names:
    // - "show-on-alt"  - visible only while ALT is pressed,
    // - "hide-on-alt"  - visible, hidden while ALT is pressed,
    // - "always"       - always visible,
    // - "never"        - never visible.
    "ally-names": %(ally-names)s,

    // Valid values: ["show-on-alt", "hide-on-alt", "always", "never"]
    // Default value: "always"
    //
    // Controls display of your own squad (platoon) member names:
    // - "show-on-alt"  - visible only while ALT is pressed,
    // - "hide-on-alt"  - visible, hidden while ALT is pressed,
    // - "always"       - always visible,
    // - "never"        - never visible.
    "squad-names": %(squad-names)s,

    // Valid values: ["username", "vehicle"]
    // Default value: "username"
    //
    // Name shown for your own squad members while ALT is NOT pressed:
    // - "username"  - player name,
    // - "vehicle"   - vehicle name.
    "squad-names-no-alt": %(squad-names-no-alt)s,

    // Valid values: ["username", "vehicle"]
    // Default value: "vehicle"
    //
    // Name shown for your own squad members while ALT is pressed:
    // - "username"  - player name,
    // - "vehicle"   - vehicle name.
    "squad-names-alt": %(squad-names-alt)s,

    // Valid values: true/false (default: true)
    // Mark detected enemy platoon members with a star or a platoon number,
    // according to the marker-position setting below.
    "mark-enemy-squads": %(mark-enemy-squads)s,

    // Valid values: ["before", "both", "after", "number-before",
    // "number-both", "number-after"] (default: "after")
    // Controls marker type and position on enemy platoon vehicle names.
    "enemy-squad-star-position": %(enemy-squad-star-position)s,

    // Valid values: true/false (default: false)
    //
    // Keeps the selected enemy platoon marker visible on the minimap even
    // while the enemy vehicle names are hidden by the enemy-names mode (only
    // relevant for "show-on-alt"/"hide-on-alt"). Requires "mark-enemy-squads".
    "enemy-squad-star-only": %(enemy-squad-star-only)s,

    // Valid values: true/false (default: false)
    // When true, detected enemy platoon member labels are not hidden by ALT
    // while "enemy-names" is set to "hide-on-alt".
    "enemy-squad-keep-visible-on-alt": %(enemy-squad-keep-visible-on-alt)s,

    // Valid values: true/false (default: false)
    // When true, platoon-number markers use normal-size digits instead of
    // superscript digits.
    "enemy-squad-number-normal-size": %(enemy-squad-number-normal-size)s,

    // Valid values: true/false (default: false)
    // When true, a space is inserted between a platoon-number marker and the
    // vehicle name (e.g. "2 Name", "2 Name 2", "Name 2").
    "enemy-squad-marker-space": %(enemy-squad-marker-space)s,

    // Valid values: true/false (default: true)
    // While you play in a platoon, pings (left click on the minimap) of your
    // own platoon - including your own - are shown in aqua blue, on the
    // minimap and in the battle world. Pings of all other players keep the
    // default yellow. Without a platoon nothing is recolored.
    "squad-ping-color-enabled": %(squad-ping-color-enabled)s,

    // Valid values: true/false (default: true)
    // Garage: As platoon commander who is not ready yet, the big button at the
    // top shows "Ready" instead of a greyed out "Battle". Clicking it only sets
    // you ready (no battle start). Once you are ready it shows "Battle" again.
    "squad-ready-button": %(squad-ready-button)s,

    // Platoon commander: if all other members are already ready, one click on
    // "Ready" sets you ready and starts the battle right away.
    // Requires "squad-ready-button".
    "squad-ready-one-click": %(squad-ready-one-click)s,

    // Platoon commander: once you are ready, the battle starts automatically as
    // soon as all other members are ready too.
    "squad-auto-start": %(squad-auto-start)s,

    // DO NOT touch "__version__" field
    "__version__": 11
}
'''
