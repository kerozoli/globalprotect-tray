import QtQuick

import org.kde.kirigami as Kirigami
import org.kde.plasma.plasmoid

Item {
    id: compact

    required property PlasmoidItem plasmoidItem

    implicitWidth: Kirigami.Units.iconSizes.smallMedium
    implicitHeight: Kirigami.Units.iconSizes.smallMedium

    Kirigami.Icon {
        anchors.fill: parent
        source: compact.plasmoidItem.iconSource
    }

    MouseArea {
        anchors.fill: parent
        hoverEnabled: true
        onClicked: compact.plasmoidItem.expanded = !compact.plasmoidItem.expanded
    }
}
