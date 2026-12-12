import QtQuick

import org.kde.plasma.plasmoid
import org.kde.plasma.plasma5support as Plasma5Support

PlasmoidItem {
    id: root

    readonly property string statusCommand: "globalprotect show --status"
    readonly property string safePortal: String(portal).replace(/[^A-Za-z0-9._:\/-]/g, "")
    readonly property string innerConnectCommand: "globalprotect connect --portal " + safePortal
    // The client expects ~/GP_HTML to exist before it writes the SAML page and
    // fails with "User authentication failed" if the directory is missing.
    readonly property string connectCommand: "sh -c 'mkdir -p $HOME/GP_HTML && exec " + innerConnectCommand + "'"
    readonly property string disconnectCommand: "globalprotect disconnect"
    readonly property string killCommand: "pkill -x globalprotect"

    readonly property string portal: {
        const configured = String(Plasmoid.configuration.portal || "").trim()
        return configured.length > 0 ? configured : "vpn.epam.com"
    }
    readonly property int pollSeconds: Math.max(5, Number(Plasmoid.configuration.pollInterval) || 15)
    readonly property int connectTimeoutSeconds: Math.max(15, Number(Plasmoid.configuration.connectTimeout) || 180)

    property string state: "unknown"
    property string statusText: i18n("Checking status…")
    property bool busy: false
    property bool statusInFlight: false
    property bool terminalPending: false
    property bool terminalAttemptActive: false
    property bool onDemandHandled: false
    readonly property bool disconnectOnDemand: Boolean(Plasmoid.configuration.disconnectOnDemand)
    property string lastError: ""
    property string watchdogAction: ""
    property string cleanupStage: ""
    property string abandonedCommand: ""
    property string terminalCommandInFlight: ""
    property var ignoredCommands: []

    readonly property bool connectAttemptActive: terminalAttemptActive || (busy && watchdogAction === "connect")
    readonly property bool staleConnectionDetected: {
        const text = (statusText + " " + lastError).toLowerCase()
        return text.indexOf("already established") !== -1
            || text.indexOf("already in use") !== -1
            || text.indexOf("another user") !== -1
    }

    readonly property string stateLabel: {
        switch (state) {
        case "connected":
            return i18n("Connected")
        case "disconnected":
            return i18n("Disconnected")
        case "connecting":
            return i18n("Connecting")
        case "ondemand":
            return i18n("On-demand")
        default:
            return i18n("Unknown")
        }
    }

    readonly property string detailText: {
        var text = String(statusText || "").trim()
        const prefix = "GlobalProtect status:"
        if (text.toLowerCase().indexOf(prefix.toLowerCase()) === 0) {
            text = text.substring(prefix.length).trim()
        }
        if (text === stateLabel) {
            return ""
        }
        return text
    }

    function resolveIcon(candidate, fallback) {
        const value = String(candidate || "").trim()
        if (value.length === 0) {
            return fallback
        }
        if (value.indexOf("file://") === 0) {
            return value
        }
        if (value.charAt(0) === "/") {
            return "file://" + value
        }
        return value
    }

    readonly property string iconSource: {
        switch (state) {
        case "connected":
            return resolveIcon(Plasmoid.configuration.iconConnected, Qt.resolvedUrl("../icons/gp-connected.png"))
        case "disconnected":
            return resolveIcon(Plasmoid.configuration.iconDisconnected, Qt.resolvedUrl("../icons/gp-disconnected.png"))
        case "connecting":
            return resolveIcon(Plasmoid.configuration.iconConnecting, Qt.resolvedUrl("../icons/gp-connecting.png"))
        case "ondemand":
            return resolveIcon(Plasmoid.configuration.iconOnDemand, Qt.resolvedUrl("../icons/gp-ondemand.png"))
        default:
            return resolveIcon(Plasmoid.configuration.iconError, Qt.resolvedUrl("../icons/gp-error.png"))
        }
    }

    Plasmoid.icon: iconSource
    Plasmoid.title: i18n("GlobalProtect")
    toolTipMainText: i18n("GlobalProtect")
    toolTipSubText: stateLabel + "\n" + i18n("Portal: %1", portal)

    compactRepresentation: CompactRepresentation {
        plasmoidItem: root
    }
    fullRepresentation: FullRepresentation {
        plasmoidItem: root
    }

    Plasma5Support.DataSource {
        id: executable
        engine: "executable"
        connectedSources: []
        interval: 0

        onNewData: (sourceName, data) => {
            const stdout = data["stdout"] || ""
            const stderr = data["stderr"] || ""
            const exitCode = data["exit code"]
            root.handleOutput(sourceName, stdout, stderr, exitCode)
        }
    }

    function runOnce(command) {
        executable.disconnectSource(command)
        executable.connectSource(command)
    }

    function forgetCommand(command) {
        const index = ignoredCommands.indexOf(command)
        if (index !== -1) {
            ignoredCommands.splice(index, 1)
        }
    }

    function ignoreCommand(command) {
        if (command.length > 0 && ignoredCommands.indexOf(command) === -1) {
            ignoredCommands.push(command)
        }
    }

    function clean(raw) {
        const stripped = String(raw).replace(/\x1b\[[0-9;?]*[A-Za-z]/g, "")
        const lines = stripped.replace(/\r/g, "\n").split("\n")
        const kept = []
        for (let i = 0; i < lines.length; i++) {
            const line = lines[i].trim()
            if (line.length > 0) {
                kept.push(line)
            }
        }
        return kept.join("\n")
    }

    function parseStatus(text) {
        const lowered = text.toLowerCase()
        if (lowered.indexOf("disconnected") !== -1) {
            return { state: "disconnected", text: text }
        }
        if (lowered.indexOf("ondemand") !== -1
                || lowered.indexOf("on-demand") !== -1
                || lowered.indexOf("on demand") !== -1) {
            return { state: "ondemand", text: text }
        }
        if (lowered.indexOf("connecting") !== -1
                || lowered.indexOf("reconnecting") !== -1
                || lowered.indexOf("authenticating") !== -1
                || lowered.indexOf("retrieving configuration") !== -1) {
            return { state: "connecting", text: text }
        }
        if (lowered.indexOf("connected") !== -1) {
            return { state: "connected", text: text }
        }
        return { state: "error", text: text.length > 0 ? text : i18n("Unknown status") }
    }

    function refreshStatus() {
        if (statusInFlight) {
            return
        }
        statusInFlight = true
        statusWatchdog.start()
        runOnce(statusCommand)
    }

    function connectVpn() {
        if (busy || cleanupStage !== "" || terminalAttemptActive) {
            return
        }
        if (statusInFlight) {
            // Avoid racing the status CLI for the GlobalProtect lock; a
            // collision makes the connect command fail with "already
            // established".
            connectRetryTimer.start()
            return
        }
        lastError = ""
        terminalPending = false
        abandonedCommand = ""

        if (Plasmoid.configuration.connectInTerminal) {
            const terminal = String(Plasmoid.configuration.terminalCommand || "konsole -e").trim()
            const command = terminal + " " + connectCommand
            forgetCommand(command)
            terminalCommandInFlight = command
            terminalPending = true
            terminalAttemptActive = true
            busy = true
            statusText = i18n("Waiting for authentication…")
            runOnce(command)
            busy = false
            terminalWatchdog.interval = connectTimeoutSeconds * 1000
            terminalWatchdog.start()
            actionRefresh.interval = 2000
            actionRefresh.start()
            return
        }

        forgetCommand(connectCommand)
        busy = true
        watchdogAction = "connect"
        abandonedCommand = connectCommand
        statusText = i18n("Connecting…")
        actionWatchdog.interval = connectTimeoutSeconds * 1000
        actionWatchdog.start()
        runOnce(connectCommand)
    }

    function disconnectVpn() {
        if (busy || cleanupStage !== "") {
            return
        }
        if (terminalAttemptActive) {
            startCleanup()
            return
        }
        lastError = ""
        terminalPending = false
        terminalAttemptActive = false
        terminalCommandInFlight = ""
        terminalWatchdog.stop()
        abandonedCommand = ""
        forgetCommand(disconnectCommand)
        busy = true
        watchdogAction = "disconnect"
        statusText = i18n("Disconnecting…")
        actionWatchdog.interval = 30000
        actionWatchdog.start()
        runOnce(disconnectCommand)
    }

    function startCleanup() {
        if (cleanupStage !== "") {
            return
        }
        ignoreCommand(abandonedCommand)
        if (terminalPending) {
            ignoreCommand(terminalCommandInFlight)
        }
        abandonedCommand = ""
        terminalPending = false
        terminalAttemptActive = false
        terminalCommandInFlight = ""
        watchdogAction = ""
        actionWatchdog.stop()
        connectingWatchdog.stop()
        terminalWatchdog.stop()
        cleanupStage = "kill"
        busy = true
        lastError = i18n("Connect timed out. Stopping the stale connect attempt…")
        statusText = lastError
        runOnce(killCommand)
        cleanupStepTimer.start()
    }

    function finishCleanup() {
        cleanupStepTimer.stop()
        connectingWatchdog.stop()
        terminalWatchdog.stop()
        terminalAttemptActive = false
        cleanupStage = ""
        abandonedCommand = ""
        watchdogAction = ""
        busy = false
        state = "disconnected"
        lastError = i18n("Connect timed out. The stale attempt was stopped and the connection was reset.")
        statusText = i18n("Connect timed out; cleanup finished.")
        actionRefresh.interval = 1500
        actionRefresh.start()
    }

    function handleOutput(sourceName, stdout, stderr, exitCode) {
        executable.disconnectSource(sourceName)
        const output = clean(stdout + "\n" + stderr)
        const ok = Number(exitCode) === 0

        if (sourceName === statusCommand) {
            statusWatchdog.stop()
            statusInFlight = false
            if (cleanupStage !== "") {
                return
            }
            if (!ok
                    && (terminalAttemptActive || busy)
                    && /already (established|in use)/i.test(output)) {
                // The daemon is busy with our own connect attempt; this is
                // transient, not a stale connection.
                statusText = i18n("GlobalProtect is busy; waiting…")
                return
            }
            if (!ok && output.length === 0) {
                state = "error"
                statusText = i18n("globalprotect did not report a status.")
                return
            }
            const parsed = parseStatus(output)
            state = parsed.state
            statusText = parsed.text
            if (terminalAttemptActive) {
                if (state === "connected") {
                    terminalAttemptActive = false
                    terminalPending = false
                    terminalCommandInFlight = ""
                    terminalWatchdog.stop()
                } else if (state !== "connecting") {
                    statusText = i18n("Waiting for the VPN to come up…")
                }
            }
            if (state === "connecting") {
                if (cleanupStage === "" && !connectingWatchdog.running) {
                    connectingWatchdog.interval = connectTimeoutSeconds * 1000
                    connectingWatchdog.start()
                }
            } else {
                connectingWatchdog.stop()
            }
            if (state === "ondemand") {
                if (disconnectOnDemand && !onDemandHandled
                        && !busy && !terminalAttemptActive && cleanupStage === "") {
                    onDemandHandled = true
                    statusText = i18n("On-demand is enabled; disconnecting as configured…")
                    disconnectVpn()
                    return
                }
            } else {
                onDemandHandled = false
            }
            return
        }

        // Output from an attempt we already abandoned (killed) is irrelevant.
        const ignoredIndex = ignoredCommands.indexOf(sourceName)
        if (ignoredIndex !== -1) {
            ignoredCommands.splice(ignoredIndex, 1)
            return
        }

        // The cleanup step timer advances the sequence on its own.
        if (cleanupStage !== ""
                && (sourceName === killCommand || sourceName === disconnectCommand)) {
            return
        }

        actionWatchdog.stop()
        watchdogAction = ""
        abandonedCommand = ""
        const wasTerminal = terminalPending
        terminalPending = false
        terminalCommandInFlight = ""
        if (wasTerminal) {
            terminalAttemptActive = false
            terminalWatchdog.stop()
        }
        busy = false
        const stale = sourceName !== disconnectCommand && /already (established|in use)/i.test(output)

        if (stale) {
            // Do not disconnect automatically: the connection may actually be
            // up or the message may come from an overlapping process. Offer
            // the explicit cleanup button instead.
            lastError = i18n("Another GlobalProtect process is active. Use 'Clean up stale connection' only if the VPN is not working.")
            statusText = lastError
            actionRefresh.interval = 2000
            actionRefresh.start()
            return
        }

        if (wasTerminal) {
            if (!ok) {
                state = "error"
                lastError = output.length > 0
                    ? output
                    : i18n("The terminal command exited with an error.")
                statusText = lastError
            }
            actionRefresh.interval = 2000
        } else if (ok) {
            lastError = ""
            statusText = sourceName === connectCommand
                ? i18n("Connect requested…")
                : i18n("Disconnect requested…")
            actionRefresh.interval = 1500
        } else {
            state = "error"
            lastError = output.length > 0 ? output : i18n("Command failed.")
            actionRefresh.interval = 2000
        }
        actionRefresh.start()
    }

    Timer {
        id: pollTimer
        interval: root.pollSeconds * 1000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: {
            if (!root.busy) {
                root.refreshStatus()
            }
        }
    }

    Timer {
        id: actionRefresh
        interval: 1500
        repeat: false
        onTriggered: root.refreshStatus()
    }

    Timer {
        id: statusWatchdog
        interval: 20000
        repeat: false
        onTriggered: {
            root.statusInFlight = false
            root.state = "error"
            root.statusText = i18n("Timed out while reading the VPN status.")
        }
    }

    Timer {
        id: actionWatchdog
        interval: 120000
        repeat: false
        onTriggered: {
            if (!root.busy) {
                return
            }
            if (root.watchdogAction === "connect") {
                root.startCleanup()
                return
            }
            root.busy = false
            root.watchdogAction = ""
            root.lastError = i18n("Disconnect timed out.")
            root.statusText = root.lastError
            actionRefresh.interval = 2000
            actionRefresh.start()
        }
    }

    Timer {
        id: cleanupStepTimer
        interval: 1000
        repeat: false
        onTriggered: {
            if (root.cleanupStage === "kill") {
                root.cleanupStage = "disconnect"
                root.runOnce(root.disconnectCommand)
                cleanupStepTimer.start()
            } else if (root.cleanupStage === "disconnect") {
                root.finishCleanup()
            }
        }
    }

    Timer {
        id: connectingWatchdog
        interval: 120000
        repeat: false
        onTriggered: {
            if (root.state !== "connecting" || root.cleanupStage !== "") {
                return
            }
            root.startCleanup()
        }
    }

    Timer {
        id: connectRetryTimer
        interval: 500
        repeat: false
        onTriggered: root.connectVpn()
    }

    Timer {
        id: terminalWatchdog
        interval: 120000
        repeat: false
        onTriggered: {
            if (!root.terminalAttemptActive || root.cleanupStage !== "") {
                return
            }
            root.startCleanup()
        }
    }

    Component.onCompleted: Qt.callLater(root.refreshStatus)
}
