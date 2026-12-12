import QtQuick
import QtQuick.Layouts
import QtQuick.Dialogs

import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCM
import org.kde.plasma.components as PlasmaComponents

KCM.SimpleKCM {
    id: page

    property alias cfg_portal: portalField.text
    property alias cfg_pollInterval: intervalSpin.value
    property alias cfg_connectTimeout: connectTimeoutSpin.value
    property alias cfg_connectInTerminal: terminalCheck.checked
    property alias cfg_terminalCommand: terminalField.text
    property alias cfg_disconnectOnDemand: disconnectOnDemandCheck.checked
    property alias cfg_iconConnected: iconConnected.text
    property alias cfg_iconDisconnected: iconDisconnected.text
    property alias cfg_iconConnecting: iconConnecting.text
    property alias cfg_iconOnDemand: iconOnDemand.text
    property alias cfg_iconError: iconError.text

    function preview(custom, fallback) {
        const value = String(custom || "").trim()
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

    Kirigami.FormLayout {
        PlasmaComponents.TextField {
            id: portalField
            Kirigami.FormData.label: i18n("Portal address:")
            placeholderText: "vpn.epam.com"
            Layout.fillWidth: true
        }

        PlasmaComponents.SpinBox {
            id: intervalSpin
            Kirigami.FormData.label: i18n("Status poll interval:")
            from: 5
            to: 3600
            stepSize: 5
            textFromValue: (value, locale) => i18np("%1 second", "%1 seconds", value)
        }

        PlasmaComponents.SpinBox {
            id: connectTimeoutSpin
            Kirigami.FormData.label: i18n("Connect timeout:")
            from: 15
            to: 900
            stepSize: 15
            textFromValue: (value, locale) => i18np("%1 second", "%1 seconds", value)
        }

        PlasmaComponents.Label {
            text: i18n("If a connect attempt, or the Connecting / Retrieving configuration status, lasts longer than this, the widget kills the stale globalprotect process and resets the connection.")
            font: Kirigami.Theme.smallFont
            opacity: 0.8
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
            Layout.maximumWidth: Kirigami.Units.gridUnit * 25
        }

        PlasmaComponents.CheckBox {
            id: terminalCheck
            Kirigami.FormData.label: i18n("Authentication:")
            text: i18n("Run connect in a terminal (for SSO or password prompts)")
        }

        PlasmaComponents.TextField {
            id: terminalField
            Kirigami.FormData.label: i18n("Terminal command:")
            placeholderText: "konsole -e"
            enabled: terminalCheck.checked
            Layout.fillWidth: true
        }

        PlasmaComponents.CheckBox {
            id: disconnectOnDemandCheck
            Kirigami.FormData.label: i18n("On-demand:")
            text: i18n("Stay disconnected (run disconnect automatically when on-demand is enabled)")
        }

        Item {
            Kirigami.FormData.isSection: true
        }

        PlasmaComponents.Label {
            text: i18n("Tray icons (PNG, SVG or any format Qt can load). Leave empty to use the bundled icon.")
            font: Kirigami.Theme.smallFont
            opacity: 0.8
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
            Layout.maximumWidth: Kirigami.Units.gridUnit * 25
        }

        RowLayout {
            Kirigami.FormData.label: i18n("Connected:")
            PlasmaComponents.TextField {
                id: iconConnected
                placeholderText: i18n("Bundled icon")
                Layout.fillWidth: true
            }
            PlasmaComponents.Button {
                text: i18n("Browse…")
                onClicked: connectedDialog.open()
            }
            Kirigami.Icon {
                source: page.preview(iconConnected.text, Qt.resolvedUrl("../../icons/gp-connected.png"))
                Layout.preferredWidth: Kirigami.Units.iconSizes.smallMedium
                Layout.preferredHeight: Kirigami.Units.iconSizes.smallMedium
            }
        }

        RowLayout {
            Kirigami.FormData.label: i18n("Disconnected:")
            PlasmaComponents.TextField {
                id: iconDisconnected
                placeholderText: i18n("Bundled icon")
                Layout.fillWidth: true
            }
            PlasmaComponents.Button {
                text: i18n("Browse…")
                onClicked: disconnectedDialog.open()
            }
            Kirigami.Icon {
                source: page.preview(iconDisconnected.text, Qt.resolvedUrl("../../icons/gp-disconnected.png"))
                Layout.preferredWidth: Kirigami.Units.iconSizes.smallMedium
                Layout.preferredHeight: Kirigami.Units.iconSizes.smallMedium
            }
        }

        RowLayout {
            Kirigami.FormData.label: i18n("Connecting:")
            PlasmaComponents.TextField {
                id: iconConnecting
                placeholderText: i18n("Bundled icon")
                Layout.fillWidth: true
            }
            PlasmaComponents.Button {
                text: i18n("Browse…")
                onClicked: connectingDialog.open()
            }
            Kirigami.Icon {
                source: page.preview(iconConnecting.text, Qt.resolvedUrl("../../icons/gp-connecting.png"))
                Layout.preferredWidth: Kirigami.Units.iconSizes.smallMedium
                Layout.preferredHeight: Kirigami.Units.iconSizes.smallMedium
            }
        }

        RowLayout {
            Kirigami.FormData.label: i18n("On-demand:")
            PlasmaComponents.TextField {
                id: iconOnDemand
                placeholderText: i18n("Bundled icon")
                Layout.fillWidth: true
            }
            PlasmaComponents.Button {
                text: i18n("Browse…")
                onClicked: onDemandDialog.open()
            }
            Kirigami.Icon {
                source: page.preview(iconOnDemand.text, Qt.resolvedUrl("../../icons/gp-ondemand.png"))
                Layout.preferredWidth: Kirigami.Units.iconSizes.smallMedium
                Layout.preferredHeight: Kirigami.Units.iconSizes.smallMedium
            }
        }

        RowLayout {
            Kirigami.FormData.label: i18n("Error / unknown:")
            PlasmaComponents.TextField {
                id: iconError
                placeholderText: i18n("Bundled icon")
                Layout.fillWidth: true
            }
            PlasmaComponents.Button {
                text: i18n("Browse…")
                onClicked: errorDialog.open()
            }
            Kirigami.Icon {
                source: page.preview(iconError.text, Qt.resolvedUrl("../../icons/gp-error.png"))
                Layout.preferredWidth: Kirigami.Units.iconSizes.smallMedium
                Layout.preferredHeight: Kirigami.Units.iconSizes.smallMedium
            }
        }
    }

    FileDialog {
        id: connectedDialog
        title: i18n("Select icon for the connected state")
        nameFilters: [i18n("Images (*.png *.svg *.jpg *.jpeg *.webp *.ico)"), i18n("All files (*)")]
        onAccepted: iconConnected.text = connectedDialog.selectedFile.toString()
    }

    FileDialog {
        id: disconnectedDialog
        title: i18n("Select icon for the disconnected state")
        nameFilters: [i18n("Images (*.png *.svg *.jpg *.jpeg *.webp *.ico)"), i18n("All files (*)")]
        onAccepted: iconDisconnected.text = disconnectedDialog.selectedFile.toString()
    }

    FileDialog {
        id: connectingDialog
        title: i18n("Select icon for the connecting state")
        nameFilters: [i18n("Images (*.png *.svg *.jpg *.jpeg *.webp *.ico)"), i18n("All files (*)")]
        onAccepted: iconConnecting.text = connectingDialog.selectedFile.toString()
    }

    FileDialog {
        id: onDemandDialog
        title: i18n("Select icon for on-demand mode")
        nameFilters: [i18n("Images (*.png *.svg *.jpg *.jpeg *.webp *.ico)"), i18n("All files (*)")]
        onAccepted: iconOnDemand.text = onDemandDialog.selectedFile.toString()
    }

    FileDialog {
        id: errorDialog
        title: i18n("Select icon for the error state")
        nameFilters: [i18n("Images (*.png *.svg *.jpg *.jpeg *.webp *.ico)"), i18n("All files (*)")]
        onAccepted: iconError.text = errorDialog.selectedFile.toString()
    }
}
