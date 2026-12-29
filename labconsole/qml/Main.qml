// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import org.kde.kirigami as K
K.ApplicationWindow {
    id: win
    title: "Lab Console"
    width: 1240; height: 812
    minimumWidth: 860; minimumHeight: 610; visible: true
    readonly property var s: bridge.state
    readonly property var t: appearance.colors
    readonly property bool demo: s.mode==="demo"
    property bool adding: false
    property var plugin: null
    property string editing: ""
    property string groupFilter: ""
    property string pluginFilter: ""
    property string query: ""
    property string filter: "All"
    property string category: "All"
    property string catalogQuery: ""
    property string returnPage: ""
    property string noticeTitle: ""
    property string message: ""
    property string removeId: ""
    property bool reviewing: false
    readonly property string page: adding ? (plugin ? "editor" : "picker") : s.page
    signal searchRequested()
    signal refreshServices()
    palette.window: t.bg; palette.base: t.panel; palette.button: t.inset
    palette.text: t.ink; palette.buttonText: t.ink; palette.windowText: t.ink
    palette.highlight: t.accent; palette.highlightedText: t.onAccent
    palette.toolTipBase: t.panel; palette.toolTipText: t.ink
    function cmd(action,params) {return bridge.command(action,params||{})}
    function select(key) {cmd("select",{key:key})}
    function services(group) {
        groupFilter=group || ""; query=""; filter="All"; select("overview")
    }
    function plugins(kind) {pluginFilter=kind||""; select("plugins")}
    function refresh() {
        if (s.busy || adding || s.mode==="locked") return
        if (page==="overview") refreshServices()
        else if (page==="resources") cmd("refresh")
    }
    function cancelForm() {
        adding=false; editing=""; plugin=null; returnPage=""
        if (s.error && s.mode!=="locked") cmd("dismiss")
    }
    function add(item,key) {
        if (s.busy || adding) return
        if (s.error) cmd("dismiss")
        returnPage=s.page
        catalogQuery=""; category="All"; editing=key||""; plugin=item||null; adding=true
    }
    function edit(card) { add(bridge.plugins.find(p=>p.kind===card.kind),card.uid) }
    function remove(card) {
        removeId=card.uid; reviewing=false
        noticeTitle="Remove "+card.label+"?"
        message="This deletes the saved connection and its credentials from this vault. The service and any files on disk stay in place."
        notice.open()
    }
    function back() {
        if (page==="editor" && !editing && returnPage!=="plugins") {
            if(s.error) cmd("dismiss")
            plugin=null
        } else if (adding) cancelForm()
        else if(s.page==="resources") select("overview")
    }
    pageStack.globalToolBar.style: K.ApplicationHeaderStyle.None
    pageStack.initialPage: K.Page {
        padding: 0
        background: Rectangle { color: win.t.bg }
        Loader {
            anchors.fill: parent
            sourceComponent: win.s.mode==="locked" ? login : workspace
        }
    }
    Component { id: login; Login { shell:win } }
    Component { id: workspace; Workspace { shell:win } }
    Shortcut { sequence:"Ctrl+L"; enabled: win.s.mode!=="locked"; onActivated:win.cmd("lock") }
    Shortcut { sequence:"F5"; enabled:!notice.opened; onActivated:win.refresh() }
    Shortcut { sequence:"Ctrl+K"; enabled:!notice.opened; onActivated:win.searchRequested() }
    Shortcut { sequence:"Ctrl+N"; enabled:win.s.mode!=="locked"&&!notice.opened; onActivated:win.add() }
    Shortcut { sequence:"Escape"; enabled:!notice.visible; onActivated:win.back() }
    Connections {
        target: bridge
        function onAlert(title,body) {
            win.reviewing=title.startsWith("Review · "); win.removeId=""
            win.noticeTitle=title; win.message=body; notice.open()
        }
        function onSaved() { win.cancelForm(); win.groupFilter=""; win.query=""; win.filter="All" }
        function onLocked() {
            win.reviewing=false; notice.close(); win.adding=false; win.editing=""; win.plugin=null; win.returnPage=""
            win.query=""; win.filter="All"; win.groupFilter=""; win.pluginFilter=""; win.catalogQuery=""
            win.message=""; win.noticeTitle=""; win.removeId=""; win.reviewing=false
        }
    }
    C.Popup {
        id: notice
        modal:true; focus:true; anchors.centerIn: parent
        width: Math.min(640,win.width-70)
        padding: 25
        closePolicy: C.Popup.CloseOnEscape
        background: Rectangle { color:win.t.panel; radius:14; border.color:win.t.line }
        C.Overlay.modal: Rectangle { color:"#85020710" }
        onClosed: {
            if(win.reviewing && win.s.mode==="vault") win.cmd("cancel")
            win.message=""; win.noticeTitle=""; win.removeId=""; win.reviewing=false
        }
        contentItem: ColumnLayout {
            spacing:18
            Ink { text:win.noticeTitle; strong:true; px:20; Layout.fillWidth:true; wrapMode:Text.Wrap }
            C.ScrollView {
                Layout.fillWidth:true; Layout.preferredHeight:Math.max(58,Math.min(body.implicitHeight+12,win.height-220))
                contentWidth:availableWidth; clip:true
                C.TextArea {
                    id:body; text:win.message; textFormat:TextEdit.PlainText
                    readOnly:true; selectByMouse:true; color:win.t.ink; wrapMode:TextEdit.Wrap
                    font.pixelSize:14; padding:6; background: null
                }
            }
            RowLayout {
                Layout.alignment:Qt.AlignRight; spacing:10
                Btn { text: win.reviewing || win.removeId ? "Cancel" : "Close"; onClicked:notice.close() }
                Btn { text:"Remove"; visible:!!win.removeId; primary:true; danger:true; objectName:"confirmRemove"
                    onClicked:{ const id=win.removeId; notice.close(); win.cmd("remove",{key:id}) } }
                Btn { text:"Confirm action"; visible:win.reviewing; primary:true; objectName:"apply"
                    onClicked:{ win.reviewing=false; notice.close(); win.cmd("apply") } }
            }
        }
    }
}
