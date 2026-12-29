// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts

ColumnLayout {
    id: cat
    required property var shell
    readonly property var t: shell.t
    readonly property bool picker: shell.adding
    readonly property var entries: bridge.plugins
    readonly property var categories: ["All"].concat([...new Set(entries.map(p=>p.category))].sort())
    readonly property string query: (picker?shell.catalogQuery:shell.pluginFilter).trim().toLowerCase()
    property string category: picker?shell.category:"All"
    property string enabledFilter: "All plugins"
    readonly property var matches: entries.filter(p=>
        (category==="All" || p.category===category) && (!query || query.split(/\s+/).every(w=>p.keywords.includes(w))) &&
        (picker ? p.enabled : enabledFilter==="All plugins" || (enabledFilter==="Enabled")===p.enabled))
    readonly property int nOn: entries.filter(p=>p.enabled).length
    readonly property bool wide: width>=875
    spacing:0
    function togglePlugin(p) {
        const previous=table.contentY
        if(shell.cmd("plugin",{kind:p.kind,enabled:!p.enabled})) {
            table.forceLayout()
            table.contentY=Math.max(0, Math.min(previous, table.contentHeight-table.height))
        }
    }
    function openPlugin(p) {
        if(picker) shell.plugin=p
        else shell.add(p)
    }
    Connections { target:shell; function onSearchRequested(){ search.forceActiveFocus();search.selectAll() } }
    RowLayout {
        Layout.fillWidth:true; spacing:12
        Btn { visible:cat.picker; plain:true; glyph:"back"; tip:"Back to services"; onClicked:shell.cancelForm() }
        ColumnLayout {
            spacing:4; Layout.fillWidth:true
            Ink { text:cat.picker?"Add service":"Plugins"; strong:true; px:28; font.letterSpacing:-.6 }
            Ink { text:cat.picker?"Choose a service type to configure a connection.":"Turning off a plugin stops access to its services and keeps their settings."
                color:cat.t.muted; Layout.fillWidth:true; wrapMode:Text.Wrap }
        }
        Btn { text:"Cancel"; visible:cat.picker; onClicked:shell.cancelForm() }
        Badge { visible:!cat.picker; label:cat.nOn+" of "+cat.entries.length+" enabled"; tone:"good" }
    }
    RowLayout {
        Layout.fillWidth:true; Layout.topMargin:24; Layout.bottomMargin:18; spacing:10
        Field {
            id:search; objectName:"catalogSearch"; search:true; Layout.fillWidth:true
            placeholderText:cat.picker?"Search services, e.g. Kubernetes, Git or SSH":"Search plugins"
            text:cat.picker?shell.catalogQuery:shell.pluginFilter
            onTextChanged: { if(cat.picker)shell.catalogQuery=text;else shell.pluginFilter=text }
            Component.onCompleted:forceActiveFocus()
            onAccepted: if(cat.picker && cat.matches.length===1) cat.openPlugin(cat.matches[0])
        }
        Pick {
            id:categoryBox; objectName:"category"; Layout.preferredWidth:170; Accessible.name:"Category"
            model:cat.categories.map(v=>v==="All"?"All categories":v)
            currentIndex:Math.max(0,cat.categories.indexOf(cat.category))
            onActivated:i=>{cat.category=cat.categories[i]; if(cat.picker)shell.category=cat.category}
        }
        Pick { visible:!cat.picker; objectName:"pluginState"; model:["All plugins","Enabled","Disabled"]
            Layout.preferredWidth:140; Accessible.name:"Plugin state"; onActivated:cat.enabledFilter=currentText }
    }
    RowLayout {
        Layout.fillWidth:true; Layout.bottomMargin:12
        Ink { text:cat.matches.length+(cat.picker?" service types":" plugins"); color:cat.t.muted; strong:true; px:13 }
        Item { Layout.fillWidth:true }
        Ink { visible:!cat.picker; text:shell.demo?"Offline demo   ·   Changes reset on exit":"Settings saved in this vault"; color:cat.t.soft; px:12 }
        Ink { visible:cat.picker; text:"Step 1 of 2"; color:cat.t.soft; px:12 }
    }
    Item {
        Layout.fillWidth:true; Layout.fillHeight:true; Layout.minimumHeight:0
        ColumnLayout {
            visible:!cat.matches.length; anchors.centerIn:parent; spacing:12
            Ink { text:"No matches"; strong:true; px:20; Layout.alignment:Qt.AlignHCenter }
            Ink { text:"Try a different search or category."; color:cat.t.muted }
            Btn { visible:cat.picker; text:"Manage plugins"; Layout.alignment:Qt.AlignHCenter
                onClicked:{shell.cancelForm();shell.plugins("")} }
        }
        GridView {
            id:table; objectName:"directory"; anchors.fill:parent; clip:true; boundsBehavior:Flickable.StopAtBounds
            cacheBuffer:0
            property int cols: cat.picker ? (cat.wide?3:2) : 1
            cellWidth:Math.floor(width/cols); cellHeight:cat.picker?138:84
            model:cat.matches
            C.ScrollBar.vertical:C.ScrollBar {}
            delegate: C.AbstractButton {
                id:tile
                required property var modelData
                readonly property var p: modelData
                width:table.cellWidth-10; height:table.cellHeight-10
                objectName:"pick-"+p.kind; hoverEnabled:true
                Accessible.name:p.kind+"   "+p.description
                onClicked: if(p.enabled && !shell.s.busy) cat.openPlugin(p)
                background:Rectangle {
                    radius:12; color:tile.hovered&&tile.p.enabled?cat.t.hover:cat.t.panel
                    border.color:(tile.hovered&&tile.p.enabled)||tile.visualFocus?cat.t.accent:cat.t.line
                    border.width:tile.visualFocus?2:1
                }
                contentItem:Item {
                    Mark { record:tile.p; x:16; y:16; side:40; opacity:tile.p.enabled?1:.5 }
                    Ink {
                        text:tile.p.kind; strong:true; px:15; x:68; y:cat.picker?16:15
                        width:parent.width-(cat.picker?104:cat.wide?405:322)
                    }
                    Ink {
                        text:cat.picker?tile.p.category:tile.p.description; color:cat.t.muted; px:13; x:68; y:40
                        width:parent.width-(cat.picker?86:cat.wide?405:322)
                    }
                    Ink {
                        text:tile.p.description; color:cat.t.muted; px:13; x:16; y:70; lineHeight:1.18
                        width:parent.width-32; visible:cat.picker; wrapMode:Text.Wrap; maximumLineCount:2
                    }
                    Glyph { visible:cat.picker; glyph:"right"; ink:cat.t.soft; x:parent.width-31; y:20; side:15 }
                    RowLayout {
                        visible:!cat.picker; anchors.right:parent.right; anchors.rightMargin:15; anchors.verticalCenter:parent.verticalCenter; spacing:14
                        Ink { visible:cat.wide; text:tile.p.enabled?tile.p.capability:"Disabled"; color:tile.p.enabled?cat.t.soft:cat.t.amber; px:12; Layout.preferredWidth:98 }
                        Ink { text:tile.p.count+(tile.p.count===1?" service":" services"); color:cat.t.muted; px:13; Layout.preferredWidth:78 }
                        Btn { text:"Add"; glyph:"add"; objectName:"from-"+tile.p.kind; Layout.preferredHeight:33; enabled:tile.p.enabled&&!shell.s.busy
                            onClicked:cat.openPlugin(tile.p) }
                        Toggle { objectName:"toggle-"+tile.p.kind; text:"Enable "+tile.p.kind; on:tile.p.enabled; enabled:!shell.s.busy
                            onClicked:cat.togglePlugin(tile.p) }
                    }
                }
            }
        }
    }
    RowLayout {
        visible:cat.picker; Layout.topMargin:6; Layout.fillWidth:true
        Ink { text:cat.entries.length-cat.nOn+" disabled plugins"; color:cat.t.muted; px:13 }
        Btn { text:"Manage plugins"; plain:true; tint:cat.t.accent; px:13; onClicked:{ shell.cancelForm(); shell.plugins("") } }
        Item { Layout.fillWidth:true }
        Ink { text:shell.demo?"Demo   ·   Preview only":"Choose Custom service for a local JSON manifest."; color:cat.t.soft; px:12 }
    }
}
