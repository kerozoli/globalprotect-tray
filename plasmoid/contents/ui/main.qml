import QtQuick

import org.kde.plasma.plasmoid
import org.kde.plasma.plasma5support as Plasma5Support

PlasmoidItem {
    id: root

    readonly property string statusCommand: "globalprotect show --status"
    readonly property string safePortal: String(portal).replace(/[^A-Za-z0-9._:\/-]/g, "")
    readonly property string connectCommand: "globalprotect connect --portal " + safePortal
    readonly property string disconnectCommand: "globalprotect disconnect"

    readonly property string portal: {
        const configured = String(Plasmoid.configuration.portal || "").trim()
        return configured.length > 0 ? configured : "vpn.epam.com"
    }
    readonly property int pollSeconds: Math.max(5, Number(Plasmoid.configuration.pollInterval) || 15)

    property string state: "unknown"
    property string statusText: i18n("Checking status…")
    property bool busy: false
    property bool statusInFlight: false
    property bool terminalPending: false
    property string lastError: ""

    readonly property string stateLabel: {
        switch (state) {
        case "connected":
            return i18n("Connected")
        case "disconnected":
            return i18n("Disconnected")
        case "connecting":
            return i18n("Connecting")
        default:
            return i18n("Unknown")
        }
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
        if (lowered.indexOf("connecting") !== -1
                || lowered.indexOf("reconnecting") !== -1
                || lowered.indexOf("authenticating") !== -1) {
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
        if (busy) {
            return
        }
        lastError = ""
        terminalPending = false

        if (Plasmoid.configuration.connectInTerminal) {
            const terminal = String(Plasmoid.configuration.terminalCommand || "konsole -e").trim()
            terminalPending = true
            busy = true
            statusText = i18n("Waiting for authentication…")
            runOnce(terminal + " globalprotect connect --portal " + safePortal)
            busy = false
            actionRefresh.interval = 2000
            actionRefresh.start()
            return
        }

        busy = true
        statusText = i18n("Connecting…")
        actionWatchdog.start()
        runOnce(connectCommand)
    }

    function disconnectVpn() {
        if (busy) {
            return
        }
        lastError = ""
        terminalPending = false
        busy = true
        statusText = i18n("Disconnecting…")
        actionWatchdog.start()
        runOnce(disconnectCommand)
    }

    function handleOutput(sourceName, stdout, stderr, exitCode) {
        executable.disconnectSource(sourceName)
        const output = clean(stdout + "\n" + stderr)
        const ok = Number(exitCode) === 0

        if (sourceName === statusCommand) {
            statusWatchdog.stop()
            statusInFlight = false
            if (!ok && output.length === 0) {
                state = "error"
                statusText = i18n("globalprotect did not report a status.")
                return
            }
            const parsed = parseStatus(output)
            state = parsed.state
            statusText = parsed.text
            return
        }

        actionWatchdog.stop()
        const wasTerminal = terminalPending
        terminalPending = false
        busy = false

        if (wasTerminal) {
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
        interval: 180000
        repeat: false
        onTriggered: {
            if (!root.busy) {
                return
            }
            root.busy = false
            root.lastError = i18n("The command is taking too long. Try again, or enable terminal mode for interactive authentication.")
            actionRefresh.interval = 2000
            actionRefresh.start()
        }
    }

    Component.onCompleted: Qt.callLater(root.refreshStatus)
}
