"""Writes Modern/Modern.xml and Menu/Settings.xml in Interface/AddOns/CherrysKit/UltimateMailMod.

The modern mail window of Ultimate Mail Mod and its settings window. RoM only runs script handlers
declared in XML, so every frame that is clicked, typed into or scrolled is declared here, and nothing
else: no textures, no positions, and one label (the ruler that text is measured with). The Lua (read
the first time a window opens) lays the frames out and draws the skins, so the game builds only these
bare frames while loading. Both files use the same templates; they are in Settings.xml, because the
hub's CherrysKit.toc loads that one first, and an update of this addon alone keeps the hub's file.

Every frame still needs a <Size> here, even though Lua sizes it. The client gives a frame declared
without one an "anchor size" of 0 x 0, which means "as big as my parent", and puts it back to its
parent's size each time something it is anchored to moves (CUiLayout::ResetSize in ui/core), undoing
SetWidth/SetHeight. Every template and every frame without a template therefore gets a 1 x 1 size.

The client also lifts a clicked frame above its siblings of the same strata and frame level, so
overlapping siblings swap places after a click. The title bar's drag area sits under the tabs and
buttons of the title bar, so those get a higher frame level, which a click can never undo.

Every handler calls UMMModern_On(event, this, ...) from Modern/Loader.lua, which looks the frame's
handler up in frame.ummOn. Run after changing the frame list: python tools/gen_umm_modern_xml.py
"""

from pathlib import Path

UMM = Path(__file__).resolve().parents[1] / "Interface/AddOns/CherrysKit/UltimateMailMod"
OUT = UMM / "Modern/Modern.xml"
SETTINGS_OUT = UMM / "Menu/Settings.xml"

INBOX_ROWS = 14
READER_ITEMS = 5
COMPOSE_SLOTS = 10
COMPOSE_PRESETS = 10
COMPOSE_SUMS = 8
GOLD_LINES = 30
MASS_MARKED_ROWS = 14
MASS_PRICES = 14
# Mass send's category boxes, 2 rows of 18 under the bags: the 35 kinds of UMMMassMarkCategory, then all of them
MASS_CATEGORIES = 36
HISTORY_NAMES = 20
SETTINGS_ROWS = 6
SETTINGS_CHECKS = 8
SETTINGS_PRESETS = 10
PICKER_ROWS = 10
PICKER_CHIPS = 5

ON = 'UMMModern_On(&quot;{event}&quot;, this{extra});'

BUTTON_EVENTS = (("OnClick", "click", ", key"), ("OnEnter", "enter", ""), ("OnLeave", "leave", ""),
                 ("OnMouseDown", "down", ", key"), ("OnMouseUp", "up", ", key"),
                 ("OnMouseWheel", "wheel", ", delta or arg1"))
SLOT_EVENTS = BUTTON_EVENTS + (("OnReceiveDrag", "drop", ""),)
HIT_EVENTS = (("OnEnter", "enter", ""), ("OnLeave", "leave", ""), ("OnMouseDown", "down", ", key"),
              ("OnMouseUp", "up", ", key"), ("OnMouseWheel", "wheel", ", delta or arg1"))
# OnKeyDown (key "BACKSPACE" with Ctrl held) and OnCursorChanged (arg1: where the cursor is, in a
# one-line box) give Ctrl+Backspace what it needs; the client has none of its own. OnMouseDown comes
# after the client put the cursor in the box.
EDIT_EVENTS = (("OnMouseDown", "down", ", key"), ("OnTextChanged", "text", ""), ("OnEnterPressed", "enterkey", ""),
               ("OnEscapePressed", "esc", ""), ("OnTabPressed", "tab", ""),
               ("OnEditFocusGained", "focus", ""), ("OnEditFocusLost", "unfocus", ""),
               ("OnEnter", "enter", ""), ("OnLeave", "leave", ""),
               ("OnKeyDown", "keydown", ", key"), ("OnCursorChanged", "cursor", ", arg1, arg2"))
# A multi-line box keeps Enter and Tab for typing: no handlers for those keys. Its cursor comes as
# line and column, which Lua can't turn into a place in the text, so it isn't followed.
BODY_EVENTS = tuple(e for e in EDIT_EVENTS if e[1] not in ("enterkey", "tab", "cursor"))
UPDATE_EVENTS = (("OnUpdate", "update", ", elapsedTime"),)
WINDOW_EVENTS = (("OnShow", "show", ""), ("OnHide", "hide", ""), ("OnMouseDown", "down", ", key"))


def scripts(events, indent):
    lines = [f'{indent}<Scripts>']
    for handler, event, extra in events:
        lines.append(f'{indent}  <{handler}>{ON.format(event=event, extra=extra)}</{handler}>')
    lines.append(f'{indent}</Scripts>')
    return lines


# Lua sets the real size; this only keeps the client from tying the frame to its parent's size.
SIZE = '<Size><AbsDimension x="1" y="1"/></Size>'
# Above the title bar's drag area (frame level 0), whatever was clicked last.
OVER_TITLE = 'frameLevel="2"'

SELECTION = '<HighlightColor r="0.10" g="0.42" b="0.52" a="0.9"/>'
# A one-line box without the game's UIPanelEditBoxTemplate, whose brown frame and bigger text sit badly
# beside the window's own buttons; Modern/Skin.lua draws the box. The client starts the line at the top
# inset (it centres nothing), and 13 high text with 5 above it stands level with the labels in a box of
# 22.
EDIT_EXTRA = ('<FontString inherits="GameEditFont"><FontHeight><AbsValue val="13"/></FontHeight></FontString>',
              '<TextInsets><AbsInset left="7" right="5" top="5" bottom="0"/></TextInsets>', SELECTION)
# A multi-line box as the classic compose window and Cherry's Info make it: UIPanelEditBoxTemplate
# draws a one-line border across the middle of a tall box. Modern/Skin.lua draws its background.
BODY_EXTRA = ('<FontString inherits="GameEditFont" spacing="1"/>',
              '<TextInsets><AbsInset left="8" right="8" top="6" bottom="6"/></TextInsets>', SELECTION)

TEMPLATES = [
    ('Button', 'UMMModernButtonTemplate', 'enableMouse="true" text=""', BUTTON_EVENTS, ()),
    ('Button', 'UMMModernSlotTemplate', 'enableMouse="true" text=""', SLOT_EVENTS, ()),
    ('Frame', 'UMMModernHitTemplate', 'enableMouse="true"', HIT_EVENTS, ()),
    ('Frame', 'UMMModernUpdateTemplate', 'hidden="true"', UPDATE_EVENTS, ()),
    # An XML frame takes the mouse only when it or its template says so (CXmlFrame), edit boxes too.
    ('EditBox', 'UMMModernEditTemplate',
     'enableMouse="true" letters="255" historyLines="0" autoFocus="false"', EDIT_EVENTS, EDIT_EXTRA),
    # numeric only filters typing; the commas come from Modern/Skin.lua (999,999,999 = 11 letters)
    ('EditBox', 'UMMModernGoldTemplate',
     'enableMouse="true" numeric="true" letters="11" historyLines="0" autoFocus="false"', EDIT_EVENTS, EDIT_EXTRA),
    ('EditBox', 'UMMModernBodyTemplate',
     'inherits="UIMultiEditBoxTemplate" enableMouse="true" multiLine="true" letters="8000" historyLines="0" '
     'autoFocus="false"', BODY_EVENTS, BODY_EXTRA),
]


# The one label declared here: without a size the client makes it as wide as its text, which no label
# made by Lua does, so Modern/Skin.lua measures with it. Outside the window, for the settings window too.
RULER = (
    '  <Frame name="UMMModernMeasure" parent="UIParent">',
    f'    {SIZE}',
    '    <Layers><Layer level="ARTWORK">',
    '      <FontString name="UMMModernRuler" inherits="GameFontNormal" justifyH="LEFT" text="">',
    '        <Anchors><Anchor point="TOPLEFT" relativeTo="$parent" relativePoint="TOPLEFT"/></Anchors>',
    '      </FontString>',
    '    </Layer></Layers>',
    '  </Frame>',
)


# The settings window is built when it is first shown, from wherever that comes.
SETTINGS_SCRIPTS = ["<Scripts>", "  <OnShow>UMMSettingsUI_Show();</OnShow>", "  <OnHide>UMMSettingsUI_Hide();</OnHide>",
                    "</Scripts>"]


def node(kind, name, template=None, attrs="", children=()):
    return (kind, name, template, attrs, list(children))


def button(name):
    return node("Button", name, "UMMModernButtonTemplate")


def buttons(prefix, count):
    return [button(f"{prefix}{i}") for i in range(1, count + 1)]


def hit(name, attrs="", children=()):
    return node("Frame", name, "UMMModernHitTemplate", attrs, children)


def edit(name, template="UMMModernEditTemplate", attrs=""):
    return node("EditBox", name, template, attrs)


def gold(name, letters=11):
    return edit(name, "UMMModernGoldTemplate", f'letters="{letters}"' if letters != 11 else "")


def frame(name, attrs="", children=()):
    return node("Frame", name, None, attrs, children)


def updater(name):
    return node("Frame", name, "UMMModernUpdateTemplate")


def window():
    inbox_rows = [node("Button", f"UMMModernInboxRow{i}", "UMMModernButtonTemplate", "",
                       [button(f"UMMModernInboxRow{i}Check")]) for i in range(1, INBOX_ROWS + 1)]
    inbox = frame("UMMModernInbox", 'hidden="true"', [
        *buttons("UMMModernInboxFilter", 4),
        button("UMMModernInboxFrom"),
        edit("UMMModernInboxSearch"),
        hit("UMMModernInboxList", "", inbox_rows),
        hit("UMMModernInboxBar", "", [button("UMMModernInboxThumb")]),
        button("UMMModernInboxTake"), button("UMMModernInboxReturn"), button("UMMModernInboxDelete"),
        button("UMMModernInboxSelect"), button("UMMModernInboxClean"),
        frame("UMMModernReader", "", [
            edit("UMMModernReaderBody", "UMMModernBodyTemplate"),
            button("UMMModernReaderShow"),
            *buttons("UMMModernReaderItem", READER_ITEMS),
            button("UMMModernReaderTake"), button("UMMModernReaderReply"), button("UMMModernReaderReturn"),
            button("UMMModernReaderDelete"), button("UMMModernReaderCOD"),
        ]),
    ])
    compose = frame("UMMModernCompose", 'hidden="true"', [
        edit("UMMModernComposeTo"), button("UMMModernComposePick"), button("UMMModernComposeLast"),
        edit("UMMModernComposeSubject"),
        edit("UMMModernComposeBody", "UMMModernBodyTemplate"),
        *[node("Button", f"UMMModernComposeSlot{i}", "UMMModernSlotTemplate") for i in range(1, COMPOSE_SLOTS + 1)],
        node("Button", "UMMModernComposeAdd", "UMMModernSlotTemplate"),
        # C.O.D., the box for gold to the name in To (up to 99,999,999,999) or the C.O.D. price, the
        # button that empties it, the way to the presets' amounts, and the presets
        button("UMMModernComposeCOD"), gold("UMMModernComposeMoney", 14), button("UMMModernComposeClear"),
        # the + that keeps the amount as a sum of its own (its own mail), and those sums as tabs
        button("UMMModernComposeAddSum"), *buttons("UMMModernComposeSum", COMPOSE_SUMS),
        button("UMMModernComposePresets"), *buttons("UMMModernComposePreset", COMPOSE_PRESETS),
        button("UMMModernComposeReset"), button("UMMModernComposeSend"),
    ])
    gold_lines = [item for i in range(1, GOLD_LINES + 1) for item in (
        edit(f"UMMModernGoldLine{i}To"), gold(f"UMMModernGoldLine{i}Amount"), button(f"UMMModernGoldLine{i}Clear"))]
    gold_mail = frame("UMMModernGoldMail", 'hidden="true"', [
        button("UMMModernGoldFill"), gold("UMMModernGoldAll"), button("UMMModernGoldAssign"),
        button("UMMModernGoldClear"), *gold_lines, button("UMMModernGoldSend"),
    ])
    # beside Compose and Gold mail: gold on hand and in the inbox, and every step of a Send
    side = frame("UMMModernSide", 'hidden="true"', [
        button("UMMModernSideInbox"), hit("UMMModernSideList"),
    ])
    mass = frame("UMMModernMass", 'hidden="true"', [
        edit("UMMModernMassTo"), button("UMMModernMassPick"), button("UMMModernMassLast"),
        edit("UMMModernMassSearch"),
        # one frame for all 180 bag slots: Modern/Mass.lua finds the slot under the cursor
        hit("UMMModernMassGrid"),
        updater("UMMModernMassHover"),
        hit("UMMModernMassMarked", "", buttons("UMMModernMassMarkedRow", MASS_MARKED_ROWS)),
        *buttons("UMMModernMassCat", MASS_CATEGORIES),
        # in place of the bags while C.O.D. prices are entered
        hit("UMMModernMassPrices", 'hidden="true"', [
            gold("UMMModernMassPriceAll"), button("UMMModernMassPriceAssign"),
            *[item for i in range(1, MASS_PRICES + 1)
              for item in (button(f"UMMModernMassPriceRow{i}"), gold(f"UMMModernMassPrice{i}"))],
        ]),
        button("UMMModernMassClear"), button("UMMModernMassCOD"), button("UMMModernMassView"),
        button("UMMModernMassSend"), button("UMMModernMassFast"),
    ])
    activity = frame("UMMModernActivity", 'hidden="true"', [
        hit("UMMModernActivityLog"),
        *buttons("UMMModernActivityName", HISTORY_NAMES),
        button("UMMModernActivityClear"),
    ])
    picker = hit("UMMModernPicker", 'frameStrata="DIALOG" hidden="true"', [
        *buttons("UMMModernPickerChip", PICKER_CHIPS),
        *buttons("UMMModernPickerRow", PICKER_ROWS),
    ])
    # over a page: the list of mails and inbox takes a Send will do, and the question before something
    # that can't be taken back
    review = hit("UMMModernReview", 'frameStrata="DIALOG" hidden="true"', [
        hit("UMMModernReviewList"), button("UMMModernReviewBack"), button("UMMModernReviewGo"),
    ])
    ask = hit("UMMModernAsk", 'frameStrata="DIALOG" hidden="true"', [
        button("UMMModernAskNo"), button("UMMModernAskYes"),
    ])
    over_title = [node("Button", name, "UMMModernButtonTemplate", OVER_TITLE)
                  for name in ("UMMModernTab1", "UMMModernTab2", "UMMModernTab3", "UMMModernTab4", "UMMModernTab5",
                               "UMMModernGear", "UMMModernClose", "UMMModernStop")]
    children = [
        hit("UMMModernTitle"),
        updater("UMMModernMover"), updater("UMMModernLater"),
        *over_title,
        inbox, compose, gold_mail, mass, activity, side, picker, review, ask,
    ]
    return ("Frame", "UMMModernFrame", None,
            'parent="UIParent" frameStrata="MEDIUM" enableMouse="true" hidden="true"', children)


def settings():
    rows = [hit(f"UMMSettingsFrameRow{i}", "", [button(f"UMMSettingsFrameRow{i}Minus"), button(f"UMMSettingsFrameRow{i}Plus")])
            for i in range(1, SETTINGS_ROWS + 1)]
    children = [
        hit("UMMSettingsFrameTitle"),
        updater("UMMSettingsFrameMover"), updater("UMMSettingsFrameLater"),
        node("Button", "UMMSettingsFrameClose", "UMMModernButtonTemplate", OVER_TITLE),
        *rows, button("UMMSettingsFrameSpeedDefaults"),
        *buttons("UMMSettingsFrameCheck", SETTINGS_CHECKS),
        *[gold(f"UMMSettingsFramePreset{i}") for i in range(1, SETTINGS_PRESETS + 1)],
        button("UMMSettingsFrameSavePresets"),
        *[button(f"UMMSettingsFrame{name}") for name in ("Check", "Trace", "Defaults", "Reset", "ConfirmNo", "ConfirmYes")],
    ]
    return ("Frame", "UMMSettingsFrame", None,
            'parent="UIParent" frameStrata="DIALOG" enableMouse="true" hidden="true"', children)


def emit(item, indent, lines):
    kind, name, template, attrs, children = item
    head = f'{indent}<{kind} name="{name}"'
    if template:
        head += f' inherits="{template}"'
    if attrs:
        head += " " + attrs
    # a frame with a template has the template's size
    own = [] if template else [SIZE]
    if name == "UMMModernFrame":
        own += scripts(WINDOW_EVENTS, "")
    if name == "UMMSettingsFrame":
        own += SETTINGS_SCRIPTS
    if not children and not own:
        lines.append(head + "/>")
        return
    lines.append(head + ">")
    lines.extend(f"{indent}  {line}" for line in own)
    if children:
        lines.append(f"{indent}  <Frames>")
        for child in children:
            emit(child, indent + "    ", lines)
        lines.append(f"{indent}  </Frames>")
    lines.append(f"{indent}</{kind}>")


UI = ('<Ui xmlns="http://www.runewaker.com/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
      'xsi:schemaLocation="http://www.runewaker.com/UI.xsd">')


def build():
    lines = [
        UI,
        "  <!-- Written by tools/gen_umm_modern_xml.py: change that file, not this one.",
        "       Ultimate Mail Mod's modern mail window: only the frames that take clicks, typing or the",
        "       mouse wheel. The Lua files here size, place and skin them the first time a mailbox opens",
        "       the window; until then each handler finds nothing to call. Every frame has a size here:",
        "       without one the client keeps resizing it to its parent. The templates are in",
        "       Menu/Settings.xml, which the game loads before this file. -->",
    ]
    emit(window(), "  ", lines)
    lines.append("</Ui>")
    return "\n".join(lines) + "\n"


def build_settings():
    lines = [
        UI,
        "  <!-- Written by tools/gen_umm_modern_xml.py: change that file, not this one.",
        "       The templates of both windows, the label that measures texts, and Ultimate Mail Mod's settings",
        "       window (/umm). Menu/Settings.lua sizes, places and skins its frames the first time it opens. -->",
    ]
    for kind, name, attrs, events, extra in TEMPLATES:
        lines.append(f'  <{kind} name="{name}" virtual="true" {attrs}>')
        lines.append(f"    {SIZE}")
        lines.extend(scripts(events, "    "))
        lines.extend(f"    {line}" for line in extra)
        lines.append(f"  </{kind}>")
    lines.extend(RULER)
    emit(settings(), "  ", lines)
    lines.append("</Ui>")
    return "\n".join(lines) + "\n"


def main():
    for path, text in ((OUT, build()), (SETTINGS_OUT, build_settings())):
        path.write_text(text, encoding="utf-8", newline="\n")
        print(f"Wrote {path.relative_to(UMM.parents[3])}")


if __name__ == "__main__":
    main()
