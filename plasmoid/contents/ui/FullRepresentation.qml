import QtQuick
import QtQuick.Layouts

import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.plasmoid

Item {
    id: full

    required property PlasmoidItem plasmoidItem

    implicitWidth: Kirigami.Units.gridUnit * 19
    implicitHeight: content.implicitHeight + Kirigami.Units.largeSpacing * 2
    Layout.preferredWidth: implicitWidth
    Layout.preferredHeight: implicitHeight

    ColumnLayout {
        id: content
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.smallSpacing

        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.smallSpacing

            Kirigami.Icon {
                source: full.plasmoidItem.iconSource
                Layout.preferredWidth: Kirigami.Units.iconSizes.medium
                Layout.preferredHeight: Kirigami.Units.iconSizes.medium
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 0

                PlasmaComponents.Label {
                    Layout.fillWidth: true
                    text: full.plasmoidItem.stateLabel
                    font.bold: true
                    elide: Text.ElideRight
                }

                PlasmaComponents.Label {
                    Layout.fillWidth: true
                    text: i18n("Portal: %1", full.plasmoidItem.portal)
                    opacity: 0.7
                    elide: Text.ElideRight
                }
            }
        }

        PlasmaComponents.Label {
            Layout.fillWidth: true
            text: full.plasmoidItem.detailText
            visible: text.length > 0
            opacity: 0.8
            wrapMode: Text.Wrap
            maximumLineCount: 2
            elide: Text.ElideRight
        }

        PlasmaComponents.Label {
            Layout.fillWidth: true
            text: full.plasmoidItem.lastError
            visible: text.length > 0
            color: Kirigami.Theme.negativeTextColor
            wrapMode: Text.Wrap
            maximumLineCount: 3
            elide: Text.ElideRight
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.smallSpacing

            PlasmaComponents.Button {
                Layout.fillWidth: true
                text: i18n("Connect")
                icon.name: "network-vpn"
                enabled: !full.plasmoidItem.busy
                    && full.plasmoidItem.cleanupStage === ""
                    && !full.plasmoidItem.connectAttemptActive
                    && full.plasmoidItem.state !== "connected"
                    && full.plasmoidItem.state !== "connecting"
                onClicked: full.plasmoidItem.connectVpn()
            }

            PlasmaComponents.Button {
                Layout.fillWidth: true
                text: i18n("Disconnect")
                icon.name: "network-disconnect"
                enabled: !full.plasmoidItem.busy
                    && full.plasmoidItem.cleanupStage === ""
                    && (full.plasmoidItem.state === "connected"
                        || full.plasmoidItem.state === "connecting")
                onClicked: full.plasmoidItem.disconnectVpn()
            }
        }

        PlasmaComponents.Button {
            Layout.fillWidth: true
            text: full.plasmoidItem.staleConnectionDetected && !full.plasmoidItem.connectAttemptActive
                ? i18n("Clean up stale connection")
                : i18n("Cancel connection attempt")
            icon.name: full.plasmoidItem.staleConnectionDetected
                ? "edit-clear-history"
                : "process-stop"
            visible: full.plasmoidItem.connectAttemptActive
                || full.plasmoidItem.state === "connecting"
                || full.plasmoidItem.cleanupStage !== ""
                || full.plasmoidItem.staleConnectionDetected
            enabled: full.plasmoidItem.cleanupStage === ""
            onClicked: full.plasmoidItem.startCleanup()
        }

        RowLayout {
            Layout.fillWidth: true

            PlasmaComponents.Button {
                text: i18n("Refresh")
                icon.name: "view-refresh"
                enabled: !full.plasmoidItem.busy
                onClicked: full.plasmoidItem.refreshStatus()
            }

            Item {
                Layout.fillWidth: true
            }

            PlasmaComponents.ToolButton {
                text: i18n("Settings")
                icon.name: "configure"
                onClicked: Plasmoid.internalAction("configure").trigger()
            }
        }
    }
}
