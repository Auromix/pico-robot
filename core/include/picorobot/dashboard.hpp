#pragma once
#include "canvas.hpp"
#include "workcell.hpp"
#include <string>

namespace pr {
constexpr int atlasWidth = 1120, atlasHeight = 1024, dockHeight = 330;
enum class Page {
    Dock,
    Places,
    Worlds,
    Assets,
    Edit,
    Transfer,
    Robots,
    Control,
    Simulation,
    Devices,
    Mechanisms,
    Help,
    Hidden
};
enum class Action {
    None,
    Page,
    Play,
    Single,
    Reset,
    Center,
    DockSide,
    Language,
    Robot,
    Arm,
    Local,
    Remote,
    Reconnect,
    Manual,
    Demo,
    EndDemo,
    Algorithm,
    Plugin,
    Trim,
    Grip,
    Space,
    Axis,
    Delta,
    Home,
    Walk,
    Place,
    World,
    Edit,
    Save,
    Cancel,
    Select,
    Rotate,
    Decoration,
    Move,
    Undo,
    Redo,
    Restore,
    Transfer,
    Mechanism,
    Drive,
    Release,
    Track,
    Scale,
    Hide
};
struct Event {
    Action act = Action::None;
    int arg = 0;
    bool operator==(const Event&) const = default;
    explicit operator bool() const { return act != Action::None; }
};
enum class Style {
    Label,
    Muted,
    Static,
    Tag,
    Tab,
    Key,
    Chosen,
    Primary,
    Stop,
    Warn,
    Alt,
    Disabled,
    Line
};
struct Label {
    ui::Rect rect;
    std::string text;
    Event event;
    Style style;
    int size = 36, align = 0;
    bool operator==(const Label&) const = default;
};
struct Menu {
    Page page = Page::Dock;
    int scroll = 0, mechanism = -1, coordinate = 0, speed = 1;
    bool walk = false, body = false, dockRight = false;
    unsigned hands = 0, controllers = 0;
    int pointing = -1;
    int handAccess = 0; // 0 no PICO permission on this runtime, 1 granted, 2 pending, 3 denied
    bool acceptsHands() const { return handAccess == 0 || handAccess == 1; }
    bool hidden() const { return page == Page::Hidden; }
    bool small() const { return page == Page::Dock; }
    bool editing() const {
        return page == Page::Edit || page == Page::Assets || page == Page::Transfer;
    }
    int height() const { return small() ? dockHeight : atlasHeight; }
    void show(Page p) {
        page = p;
        scroll = 0;
        walk = false;
    }
};
inline std::string decimal(float n, int precision = 1) {
    char s[48];
    std::snprintf(s, sizeof(s), "%.*f", precision, double(n));
    return s;
}
inline std::string localized(std::string_view first, std::string_view second, bool en) {
    return std::string(en ? second : first);
}
inline std::string message(const Workcell& c) {
    auto tr = [&](const char* a, const char* b) { return localized(a, b, c.english); };
    if (c.fault)
        return tr("物理引擎暂停，请复位", "Physics stopped. Reset to continue.");
    if (c.host && !c.connected() && !c.editor.editing) {
        switch (c.link.phase) {
        case Connection::Phase::Mismatch:
            return tr("版本不一致，请核对场景和机型包", "Robot or scene version mismatch");
        case Connection::Phase::Rejected:
            return tr("主机拒绝指令，请检查算法后重连",
                      "Command rejected. Check policy and reconnect.");
        case Connection::Phase::Lost:
            return c.link.expiredAfter > 0 ? tr("连接超时，仿真已暂停", "Link timed out. Paused.")
                                           : tr("连接已断开，仿真已暂停", "Link lost. Paused.");
        default:
            return tr("正在加载主机物理模型…", "Loading physics on the host…");
        }
    }
    switch (c.note) {
    case Note::Ready:
        return tr("指向按钮，捏合选择", "Point and pinch to select.");
    case Note::Bounds:
        return tr("超出可达范围，已保持上个目标", "Out of reach. Previous target held.");
    case Note::Occupied:
        return tr("此处空间不足，请换个位置", "Placement blocked. Choose another spot.");
    case Note::NoSpace:
        return tr("该区域放不下这件物品", "This asset does not fit in that zone.");
    case Note::Saved:
        return tr("布局已保存，仿真已复位", "Layout saved. Simulation reset.");
    case Note::Unsaved:
        return tr("保存失败，编辑仍保留", "Could not save. Your draft is still open.");
    case Note::InvalidLayout:
        return tr("布局与当前场景不匹配", "Layout does not match the scene.");
    case Note::Tracking:
        return tr("追踪中断，已暂停", "Tracking lost. Simulation paused.");
    case Note::NoPolicy:
        return tr("主机未加载算法", "No host policy installed.");
    case Note::NoObject:
        return tr("夹爪附近没有可抓的小物品", "No suitable object near this tool.");
    case Note::Disconnected:
        return tr("连接中断，已暂停", "Connection lost. Simulation paused.");
    case Note::Paused:
        return tr("仿真已暂停", "Simulation paused.");
    case Note::Reset:
        return tr("已回到保存的初始布局", "Restored your saved layout.");
    case Note::Edit:
        return tr("编辑期间仿真暂停，保存后复位", "Editing pauses physics. Saving resets it.");
    case Note::Restored:
        return tr("已恢复默认布局，保存后生效", "Default layout restored in draft.");
    case Note::Focus:
        return tr("请选择要操作的手臂", "Select an arm.");
    default:
        return "";
    }
}
struct Sheet {
    int height = 0;
    std::vector<Label> elements;
    bool operator==(const Sheet&) const = default;
    Event hit(int x, int y) const {
        for (auto it = elements.rbegin(); it != elements.rend(); ++it)
            if (it->event && it->style != Style::Disabled && it->rect.hit(x, y))
                return it->event;
        return {};
    }
    void paint(ui::Canvas& canvas, Event hover = {}) const {
        using namespace ui;
        constexpr uint32_t ink = 0x162d31, soft = 0x566769, stone = 0xf6f5ee, white = 0xffffff,
                           teal = 0x00695d, mint = 0xc2ebdc, pale = 0xe7ede9, brick = 0xb94a31;
        canvas.begin(atlasWidth, height);
        if (!height)
            return;
        canvas.box({0, 0, atlasWidth, height}, 48, stone);
        // Interlocking rail and pivot, sized for a two-eye view.
        canvas.box({36, 29, 62, 62}, 19, teal);
        canvas.stroke(51, 68, 69, 45, 8, white);
        canvas.stroke(69, 45, 82, 67, 8, white);
        canvas.circle(51, 68, 8, mint);
        canvas.circle(83, 68, 8, mint);
        canvas.circle(69, 45, 9, white);
        canvas.circle(69, 45, 4, teal);
        for (const auto& e : elements) {
            uint32_t bg = 0, fg = ink;
            auto r = e.rect;
            if (e.style == Style::Line) {
                canvas.box(r, 0, 0xd2ded9);
                continue;
            }
            switch (e.style) {
            case Style::Muted:
                fg = soft;
                break;
            case Style::Warn:
                fg = brick;
                break;
            case Style::Static:
                bg = pale;
                break;
            case Style::Key:
                bg = white;
                break;
            case Style::Alt:
                bg = pale;
                break;
            case Style::Tab:
                bg = 0xe4e9e5;
                break;
            case Style::Chosen:
                bg = mint;
                fg = teal;
                break;
            case Style::Tag:
                bg = 0xdfeae5;
                fg = teal;
                break;
            case Style::Primary:
                bg = teal;
                fg = white;
                break;
            case Style::Stop:
                bg = ink;
                fg = white;
                break;
            case Style::Disabled:
                bg = 0xededeb;
                fg = 0x899494;
                break;
            default:
                break;
            }
            bool hot = e.event && hover == e.event && e.style != Style::Disabled;
            if (bg) {
                canvas.box(r, 22, hot ? 0xe58e3c : e.style == Style::Key ? 0xcad8d1 : bg);
                int pad = hot ? 6 : e.style == Style::Key ? 2 : 0;
                if (pad)
                    canvas.box(r.pad(pad, pad), 22 - pad, bg);
            }
            canvas.text(r.pad(bg ? 12 : 0, 0), e.text, float(e.size), fg, e.align);
        }
    }
};
inline Sheet dashboard(const Workcell& c, const Menu& m) {
    using namespace ui;
    Sheet sheet;
    if (m.hidden())
        return sheet;
    sheet.height = m.height();
    const auto& w = c.world();
    const auto& r = c.robot();
    const auto& ed = c.editor;
    const auto& active = w.areas[c.area];
    bool en = c.english;
    auto tr = [&](std::string_view a, std::string_view b) { return localized(a, b, en); };
    auto title = [&](const auto& o) { return tr(o.name, o.en); };
    auto label = [&](Rect rect, std::string text, Style style = Style::Label, int px = 36,
                     int align = -1) {
        sheet.elements.push_back({rect, std::move(text), {}, style, px, align});
    };
    auto button = [&](Rect rect, std::string text, Action action, int arg = 0, Style s = Style::Key,
                      int px = 36) {
        sheet.elements.push_back({rect, std::move(text), {action, arg}, s, px, 0});
    };
    auto page = [&](Rect rect, std::string text, Page p, Style s = Style::Key, int px = 36) {
        button(rect, std::move(text), Action::Page, int(p), s, px);
    };
    auto line = [&](int y) { label({36, y, 1048, 2}, "", Style::Line); };
    auto row = [](int y, int i, int n, int h = 90, int gutter = 14) {
        int width = (1048 + gutter) / n;
        return Rect{36 + i * width, y, width - gutter, h};
    };
    auto yes = [](bool b) { return b ? Style::Chosen : Style::Key; };
    auto enabled = [](bool b) { return b ? Style::Key : Style::Disabled; };
    auto nameOf = [&](int i) { return title(w.items[i]); };
    auto armTitle = [&](int i) {
        if (r.arms == 1)
            return tr("机械臂", "Arm");
        auto name = r.rig->chains[i].joints[0].name;
        if (name.starts_with("left_"))
            return tr("左臂", "Left");
        if (name.starts_with("right_"))
            return tr("右臂", "Right");
        return tr("手臂 ", "Arm ") + std::to_string(i + 1);
    };
    auto header = [&](std::string text, std::string detail) {
        label({42, 347, 610, 64}, std::move(text), Style::Label, 44);
        label({656, 347, 422, 64}, std::move(detail), Style::Muted, 30, 1);
    };
    auto info = [&](int y, std::string text) {
        label({44, y, 1032, 61}, std::move(text), Style::Muted, 31);
    };
    auto nextPage = [&](int total, int perPage, Page back) {
        page(row(893, 0, 3), tr("返回", "Back"), back, Style::Alt);
        button(row(893, 1, 3), tr("上一页", "Previous"), Action::Page, -1, enabled(m.scroll > 0));
        button(row(893, 2, 3), tr("下一页", "Next"), Action::Page, -2,
               enabled((m.scroll + 1) * perPage < total));
    };
    auto status = c.host ? (c.connected() ? (c.link.newton ? "Newton" : tr("主机", "Host"))
                                          : tr("未连接", "Offline"))
                         : tr("单机", "Local");
    label({117, 22, 277, 78}, "PICO Robot", Style::Label, 45);
    label({411, 24, 334, 74},
          std::string(status) + "  ·  " +
              (ed.editing ? tr("编辑中", "Editing")
               : c.paused ? tr("暂停", "Paused")
                          : tr("运行中", "Running")),
          Style::Tag, 30, 0);
    page({770, 20, 134, 82}, tr("帮助", "Help"), Page::Help,
         ed.editing ? Style::Disabled : Style::Alt, 31);
    button({920, 20, 164, 82}, m.small() ? tr("隐藏", "Hide") : tr("收起", "Close"),
           m.small() ? Action::Hide : Action::Page, int(Page::Dock),
           ed.editing ? Style::Disabled : Style::Key, 31);
    auto nav = [&](int i, std::string name, Page p, bool child = false) {
        page(row(124, i, 5, 96), name, p,
             ed.editing               ? Style::Disabled
             : (m.page == p || child) ? Style::Chosen
                                      : Style::Tab,
             37);
    };
    nav(0, tr("场景", "Scene"), Page::Places, m.page == Page::Worlds || m.page == Page::Mechanisms);
    nav(1, tr("机器人", "Robot"), Page::Robots);
    nav(2, tr("操控", "Control"), Page::Control, m.page == Page::Devices);
    nav(3, tr("仿真", "Physics"), Page::Simulation);
    button(row(124, 4, 5, 96), c.paused ? tr("运行", "Run") : tr("暂停", "Pause"), Action::Play, 0,
           !c.available() ? Style::Disabled
           : c.paused     ? Style::Primary
                          : Style::Stop,
           39);
    std::string msg = message(c);
    const bool needHands = !m.hands && !m.acceptsHands();
    if (needHands && (msg.empty() || c.note == Note::Ready) &&
        (!m.controllers || m.page == Page::Devices || m.page == Page::Help))
        msg = m.handAccess == 3
                  ? tr("请在系统设置里允许手部追踪", "Allow hand tracking in system settings.")
                  : tr("请在系统提示中允许手部追踪", "Allow hand tracking when prompted.");
    if (m.walk)
        msg = tr("指向空地，捏合移动；再按一次取消", "Pinch at a clear floor spot to move.");
    if (ed.invalid)
        msg = tr("无法放置，松手即可取消", "Blocked. Release to cancel.");
    // The shortcut never covers a permission prompt or a warning. An
    // explicitly selected policy retains its Run/Pause semantics.
    Event shortcut;
    if (m.small() && !m.walk && c.available() && !c.custom && (!needHands || m.controllers) &&
        (msg.empty() || c.note == Note::Ready || c.note == Note::Reset || c.note == Note::Paused)) {
        if (c.mode == Mode::Lift)
            shortcut = {Action::EndDemo};
        else if (c.paused && c.mode == Mode::Direct)
            shortcut = {c.area == w.initial ? Action::Demo : Action::Edit};
    }
    if (m.small() && !m.walk && c.host && !c.fault && !ed.editing &&
        c.link.phase == Connection::Phase::Lost && (!needHands || m.controllers))
        shortcut = {Action::Reconnect};
    if (!msg.empty())
        label({44, 235, shortcut ? 708 : 1032, 69}, msg,
              c.fault || ed.invalid || (c.linkFailed() && !ed.editing) ||
                      (needHands && m.handAccess == 3) || c.note == Note::Bounds ||
                      c.note == Note::Occupied
                  ? Style::Warn
                  : Style::Muted,
              33, 0);
    else {
        std::string context = std::string(r.name) + "  ·  " + armTitle(c.arm);
        if (m.pointing >= 0)
            context = nameOf(m.pointing) + "  ·  " + tr("捏合拖动", "Pinch to move");
        if (ed.selected >= 0)
            context = nameOf(ed.selected) + "  ·  " + title(w.areas[ed.draft[ed.selected].area]);
        if (c.mode == Mode::Lift)
            context = tr("垂直抓取", "Vertical lift") + "  ·  " + nameOf(c.lift.item);
        if (c.mode == Mode::Host)
            context = tr("外部算法", "Host policy");
        if (c.mode == Mode::Trim)
            context = tr("腰踝微调", "Body trim") + "  ·  " + armTitle(c.arm);
        if (shortcut && m.pointing < 0 && c.mode == Mode::Direct)
            context = std::string(r.name) + "  ·  " + title(active);
        label({44, 235, 680, 69}, context, Style::Muted, 32);
        if (!shortcut)
            label({741, 235, 335, 69}, title(w) + "  /  " + title(active), Style::Muted, 32, 1);
    }
    if (shortcut)
        button({770, 235, 314, 78},
               shortcut.act == Action::Reconnect ? tr("重连并复位", "Reset & retry")
               : shortcut.act == Action::EndDemo ? tr("结束演示", "End demo")
               : shortcut.act == Action::Demo    ? tr("抓取演示", "Try a lift")
                                                 : tr("编辑布局", "Edit layout"),
               shortcut.act, 0, shortcut.act == Action::EndDemo ? Style::Key : Style::Chosen, 33);
    if (m.small())
        return sheet;
    line(321);
    if (m.page == Page::Places || m.page == Page::Transfer) {
        bool transfer = m.page == Page::Transfer && ed.selected >= 0 && ed.selected < w.count;
        header(transfer ? tr("选择摆放区域", "Move to a zone")
                        : title(w) + "   " + decimal(w.areaM2, 0) + " m²",
               transfer       ? nameOf(ed.selected)
               : w.stops > 12 ? ""
                              : tr("选择观察位置", "Jump to a view"));
        for (int i = 0; i < 12 && m.scroll * 12 + i < w.stops; ++i) {
            int index = m.scroll * 12 + i;
            bool ok = !transfer || w.patch(ed.selected, index).exists();
            button(row(432 + i / 3 * 103, i % 3, 3), title(w.areas[index]),
                   transfer ? Action::Transfer : Action::Place, index,
                   ok ? yes(index == c.area) : Style::Disabled);
        }
        if (w.stops > 12 && transfer)
            nextPage(w.stops, 12, Page::Edit);
        else if (transfer)
            page(row(893, 0, 1), tr("返回编辑", "Back to layout"), Page::Edit);
        else {
            if (w.stops > 12) {
                button({683, 343, 188, 70}, tr("上一页", "Previous"), Action::Page, -1,
                       enabled(m.scroll > 0), 29);
                button({889, 343, 188, 70}, tr("下一页", "Next"), Action::Page, -2,
                       enabled((m.scroll + 1) * 12 < w.stops), 29);
            }
            page(row(893, 0, 4), tr("场景库", "Scenes"), Page::Worlds);
            page(row(893, 1, 4), tr("门与抽屉", "Fixtures"), Page::Mechanisms);
            button(row(893, 2, 4), tr("自由移动", "Teleport"), Action::Walk, 0, yes(m.walk));
            button(row(893, 3, 4), tr("编辑布局", "Edit layout"), Action::Edit, 0, Style::Primary);
        }
    } else if (m.page == Page::Worlds) {
        header(tr("场景库", "Scenes"), tr("切换场景将复位", "Changing scene resets physics"));
        for (int i = 0; i < 4 && i + m.scroll * 4 < worldCount; ++i) {
            int j = i + m.scroll * 4;
            button(row(432 + 104 * i, 0, 1),
                   title(worlds[j]) + "    " + decimal(worlds[j].areaM2, 0) + " m²", Action::World,
                   j, yes(j == c.scene));
        }
        nextPage(worldCount, 4, Page::Places);
    } else if (m.page == Page::Assets || m.page == Page::Mechanisms) {
        bool choosing = m.page == Page::Assets;
        std::vector<int> items;
        for (int j = 0; j < 2; ++j)
            for (int i = 0; i < w.count; ++i) {
                const auto& o = w.items[i];
                int a = choosing ? ed.draft[i].area : o.area;
                if ((choosing ? o.movable() : o.driven()) && ((a == c.area) == (j == 0)))
                    items.push_back(i);
            }
        int selected = choosing ? ed.selected : m.mechanism;
        if (selected >= w.count || (selected >= 0 && !choosing && !w.items[selected].driven()))
            selected = -1;
        std::string detail =
            selected < 0 ? std::to_string(items.size()) + tr(" 件", " entries") : nameOf(selected);
        if (selected >= 0 && !choosing) {
            float value = c.state.objects[selected].value;
            detail += "   ";
            detail += w.items[selected].motion == Constraint::Slide
                          ? decimal(value * 1000, 1) + " mm"
                          : decimal(value * 180 / pi, 1) + "°";
        }
        header(choosing ? tr("可摆放资产", "Moveable assets") : tr("活动机构", "Fixtures"), detail);
        int perPage = choosing ? 12 : 9;
        for (int j = 0; j < perPage && j + m.scroll * perPage < int(items.size()); ++j) {
            int i = items[m.scroll * perPage + j];
            int a = choosing ? ed.draft[i].area : w.items[i].area;
            button(row(425 + j / 3 * 102, j % 3, 3), nameOf(i) + " · " + title(w.areas[a]),
                   choosing ? Action::Select : Action::Mechanism, i, yes(i == selected), 31);
        }
        if (!choosing) {
            auto state = selected >= 0 ? Style::Primary : Style::Disabled;
            const bool negative = selected >= 0 && w.items[selected].lo < 0;
            const bool positive = selected < 0 || w.items[selected].hi > 0;
            if (negative && positive) {
                button(row(738, 0, 4), tr("反向", "Reverse"), Action::Drive, -1, state, 32);
                button(row(738, 1, 4), tr("回正", "Neutral"), Action::Drive, 0);
                button(row(738, 2, 4), tr("释放", "Release"), Action::Release);
                button(row(738, 3, 4), tr("正向", "Forward"), Action::Drive, 1, state, 32);
            } else {
                bool spring = selected >= 0 && w.items[selected].sprung;
                button(row(738, 0, 3), tr("收回", "Close"), Action::Drive, 0, state);
                button(row(738, 1, 3), tr("释放", "Release"), Action::Release, 0,
                       enabled(selected >= 0));
                button(row(738, 2, 3), spring ? tr("按下", "Press") : tr("打开", "Open"),
                       Action::Drive, negative ? -1 : 1, state);
            }
        }
        nextPage(int(items.size()), perPage, choosing ? Page::Edit : Page::Places);
    } else if (m.page == Page::Edit) {
        bool chosen = ed.selected >= 0;
        auto style = enabled(chosen);
        header(chosen ? nameOf(ed.selected) : tr("调整布局", "Arrange scene"),
               tr("捏合拖放，松开定位", "Pinch, move, release"));
        page(row(428, 0, 3), tr("选择资产", "Assets"), Page::Assets, Style::Primary);
        page(row(428, 1, 3), tr("移至区域", "Move to"), Page::Transfer, style);
        button(row(428, 2, 3), tr("恢复默认", "Defaults"), Action::Restore, 0, Style::Alt);
        const std::string move[] = {tr("向左", "Left"), tr("向右", "Right"), tr("远离", "Away"),
                                    tr("拉近", "Closer")};
        for (int i = 0; i < 4; ++i)
            button(row(540, i, 4), move[i], Action::Move, i, style);
        button(row(650, 0, 2), tr("左转 15°", "Rotate left 15°"), Action::Rotate, 1, style);
        button(row(650, 1, 2), tr("右转 15°", "Rotate right 15°"), Action::Rotate, -1, style);
        bool accessory = chosen && w.items[ed.selected].decoration.exists();
        int cols = accessory ? 3 : 2;
        button(row(762, 0, cols), tr("撤销", "Undo"), Action::Undo, 0,
               enabled(!ed.previous.empty()));
        button(row(762, 1, cols), tr("重做", "Redo"), Action::Redo, 0,
               enabled(!ed.following.empty()));
        if (accessory) {
            const auto& d = w.items[ed.selected].decoration;
            button(row(762, 2, cols),
                   c.detached(ed.selected) ? tr(d.attach, d.attachEn) : tr(d.remove, d.removeEn),
                   Action::Decoration, 0, Style::Alt);
        }
        button(row(893, 0, 2), tr("取消编辑", "Cancel"), Action::Cancel);
        button(row(893, 1, 2), tr("保存并复位", "Save and reset"), Action::Save, 0, Style::Primary);
    }

    else if (m.page == Page::Robots) {
        header(tr("选择机器人", "Robot library"),
               tr("切换机型将复位", "Changing robot resets physics"));
        int per = 3;
        for (int i = 0; i < per && m.scroll * per + i < robotCount; ++i) {
            int j = m.scroll * per + i;
            const auto& entry = robots[j];
            auto kind = entry.arms > 1 ? tr("双臂", "dual arm") : tr("单臂", "single arm");
            auto details = std::to_string(entry.dof()) + tr(" 轴", " axes");
            button(row(432 + i * 104, 0, 1),
                   std::string(entry.name) + "     ·     " + kind + "    " + details, Action::Robot,
                   j, yes(c.model == j));
        }
        for (int j = 0; j < r.arms; ++j)
            button(row(759, j, r.arms), armTitle(j), Action::Arm, j, yes(j == c.arm));
        if (robotCount > per)
            nextPage(robotCount, per, Page::Control);
        else {
            button(row(893, 0, 2), tr("回到机器人", "Go to robot"), Action::Place, w.initial);
            page(row(893, 1, 2), tr("设置操控", "Open controls"), Page::Control, Style::Primary);
        }
    } else if (m.page == Page::Control) {
        auto tool = c.goal().space == Space::Tool;
        bool manual = c.mode == Mode::Direct;
        auto& measured = c.state.arms[c.arm];
        auto tcp = forwardKinematics(r, c.arm, measured).tcp;
        header(armTitle(c.arm) + "  ·  " +
                   (manual ? tr("手动控制", "Manual control") : tr("算法控制", "Policy active")),
               tr("夹爪间距  ", "Opening  ") + decimal(measured.gap() * 1000) + " mm");
        button(row(419, 0, 3), tr("末端控制", "Tool pose"), Action::Space, 0, yes(tool && manual));
        button(row(419, 1, 3), tr("关节控制", "Joints"), Action::Space, 1, yes(!tool && manual));
        page(row(419, 2, 3), tr("输入设备", "Input"), Page::Devices);
        int count = tool ? 6 : r.dof(c.arm);
        for (int j = 0; j < count; ++j) {
            static const char* axes[] = {"X", "Y", "Z", "Rx", "Ry", "Rz"};
            button(row(524, j, count, 85, 10), tool ? axes[j] : "J" + std::to_string(j + 1),
                   Action::Axis, j,
                   manual ? yes(j == (tool ? m.coordinate : c.axis)) : Style::Disabled, 32);
        }
        auto i = tool ? m.coordinate : c.axis;
        Quat q = tcp.r;
        Vec euler = {std::atan2(2 * (q.w * q.x + q.y * q.z), 1 - 2 * (q.x * q.x + q.y * q.y)),
                     std::asin(bounded(2 * (q.w * q.y - q.z * q.x), -1, 1)),
                     std::atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))};
        float cur = tool ? (i < 3 ? tcp.p : euler)
                               .dot(i % 3 == 0   ? right
                                    : i % 3 == 1 ? forward
                                                 : up)
                         : measured.q[i];
        bool distance = tool ? i < 3 : r.rig->chains[c.arm].joints[i].slide;
        std::string units = distance ? " mm" : "°";
        auto fmt = [&](float n) { return decimal(n * (distance ? 1000 : 180 / pi)) + units; };
        auto inc = distance ? "10 mm" : "2°";
        button({36, 627, 290, 90}, std::string("− ") + inc, Action::Delta, -1, enabled(manual));
        label({341, 627, 438, 90}, fmt(cur), Style::Static, 40, 0);
        button({794, 627, 290, 90}, std::string("+ ") + inc, Action::Delta, 1, enabled(manual));
        info(735, !manual ? tr("选择末端或关节控制，接管当前手臂",
                               "Select Tool pose or Joints to take control.")
                  : tool
                      ? tr("在空处捏合并移动手腕，另一手捏合切换夹爪",
                           "Pinch in space to steer. Other hand toggles grip.")
                      : std::string(r.rig->chains[c.arm].joints[i].name) + "   " +
                            fmt(r.limitAt(c.arm, i).low) + "  –  " + fmt(r.limitAt(c.arm, i).high));
        button(row(803, 0, 3, 83), tr("张开", "Open"), Action::Grip, 0, enabled(manual));
        button(row(803, 1, 3, 83), tr("闭合", "Close"), Action::Grip, 1, enabled(manual));
        button(row(803, 2, 3, 83), tr("回零位", "Home"), Action::Home, 0, enabled(manual));
        page(row(903, 0, 2, 84), tr("选择手臂", "Select arm"), Page::Robots, Style::Alt);
        button(row(903, 1, 2, 84), tr("收起并操作", "Operate"), Action::Page, int(Page::Dock),
               Style::Primary);
    } else if (m.page == Page::Simulation) {
        header(tr("物理引擎", "Physics engine"), "2 ms    /    " + decimal(c.state.time()) + " s");
        button(row(420, 0, 2), tr("单机  ·  MuJoCo", "Local  ·  MuJoCo"), Action::Local, 0,
               yes(!c.host));
        button(row(420, 1, 2), tr("主机  ·  Newton", "Host  ·  Newton"), Action::Remote, 0,
               yes(c.host));
        info(518,
             c.host ? c.connected() ? tr("已连接  ·  往返时间 ", "Connected  ·  RTT  ") +
                                          decimal(float(c.link.rtt) * 1000) + " ms"
                      : c.link.expiredAfter > 0
                          ? tr("上次等待 ", "Last wait ") +
                                decimal(float(c.link.expiredAfter) * 1000, 0) +
                                tr(" ms，重连将复位并暂停", " ms. Reconnecting resets and pauses.")
                          : tr("启动 Mac 或 Ubuntu 服务，经 USB 连接",
                               "Run the companion on Mac or Ubuntu over USB.")
                    : tr("独立运行，无需电脑。切换物理引擎将复位",
                         "No computer needed. Changing engine resets physics."));
        button(row(585, 0, 3), tr("复位", "Reset"), Action::Reset);
        button(row(585, 1, 3), tr("单步", "Step"), Action::Single, 0,
               enabled(c.available() && c.paused));
        button(row(585, 2, 3), tr("重新连接", "Reconnect"), Action::Reconnect, 0, enabled(c.host));
        line(707);
        label({44, 728, 580, 62}, tr("控制算法", "Policy"), Style::Label, 41);
        auto option = [&](int i, const std::string& caption, Action action, Mode mode,
                          bool active) {
            button(row(806, i, 4), caption, action, 0,
                   !c.available() || !active ? Style::Disabled : yes(c.mode == mode), 32);
        };
        bool tracked = m.body && BodyTrim::available(c.body);
        option(0, tr("手动控制", "Manual"), Action::Manual, Mode::Direct, true);
        option(1, tr("垂直抓取", "Vertical lift"), Action::Algorithm, Mode::Lift, true);
        option(2, tr("腰踝微调", "Body trim"), Action::Trim, Mode::Trim, tracked);
        option(3, tr("外部算法", "Host policy"), Action::Plugin, Mode::Host,
               c.host && c.link.plugin);
        info(915, c.mode == Mode::Lift   ? tr("按运行，抓起夹爪下方的小物品再放回",
                                              "Press Run to lift an object and put it down.")
                  : c.mode == Mode::Host ? tr("按运行，使用主机已加载的算法",
                                              "Press Run to use the loaded host policy.")
                  : c.mode == Mode::Trim ? tr("站稳按运行，轻移腰部，末端最多平移 3 厘米",
                                              "Stand still, run, then shift hips. Limit 3 cm.")
                  : !m.body              ? tr("腰踝微调需要在操控的输入设备里启用身体追踪",
                                              "Enable body input in Control / Input for trim.")
                  : !tracked ? tr("请校准腰部和双踝，双脚分开站稳",
                                  "Calibrate waist and both ankles. Stand feet apart.")
                             : tr("选择控制算法，再按运行", "Select a policy, then press Run."));
    } else if (m.page == Page::Devices) {
        header(tr("输入设备", "Input devices"), tr("设备由系统识别", "Detected by OpenXR"));
        auto state = [&](int y, std::string name, bool left, bool right) {
            label({48, y, 334, 80}, name, Style::Label, 34);
            label({394, y, 320, 80},
                  left ? tr("左侧  ·  已追踪", "Left  ·  tracked")
                       : tr("左侧  ·  无信号", "Left  ·  idle"),
                  left ? Style::Chosen : Style::Static, 31, 0);
            label({732, y, 338, 80},
                  right ? tr("右侧  ·  已追踪", "Right  ·  tracked")
                        : tr("右侧  ·  无信号", "Right  ·  idle"),
                  right ? Style::Chosen : Style::Static, 31, 0);
        };
        state(428, tr("裸手", "Hands"), m.hands & 1, m.hands & 2);
        state(522, tr("手柄", "Controllers"), m.controllers & 1, m.controllers & 2);
        state(616, tr("脚踝", "Ankles"), c.body.valid(1), c.body.valid(2));
        label({48, 713, 408, 74},
              c.body.valid(0) ? tr("腰部已追踪", "Waist tracked") : tr("腰部无信号", "Waist idle"),
              Style::Muted, 33);
        button({472, 709, 602, 82},
               m.body ? tr("关闭身体追踪", "Disable body input")
                      : tr("启用身体追踪", "Enable body input"),
               Action::Track, 0, yes(m.body), 32);
        info(809, tr("腰踝姿态供算法使用，需系统支持并完成校准",
                     "Waist and ankle poses require system calibration."));
        button(row(895, 0, 2), tr("手部增益  ", "Hand gain  ") + decimal((m.speed + 1) * .5f) + "×",
               Action::Scale);
        page(row(895, 1, 2), tr("返回操控", "Back to controls"), Page::Control, Style::Primary);
    } else if (m.page == Page::Help) {
        header(tr("第一次操作", "Getting started"), "Auromix   /   0.3");
        info(432, tr("用手指向按钮，拇指与食指捏合。手柄使用扳机。",
                     "Point and pinch thumb to index, or use the trigger."));
        info(505, tr("按运行后，捏住物品拖动，松手让物品自然落下。",
                     "Press Run, pinch an object and release to drop it."));
        info(578, tr("捏住空处移动手臂，另一只手捏合可开合夹爪。",
                     "Pinch in space to steer. Pinch the other hand to grip."));
        info(651, tr("掌心朝上稍作停留，可唤回菜单。手柄可双握持。",
                     "Palm up or squeeze both grips to recall the menu."));
        info(724, tr("在仿真里选垂直抓取，按运行即可看抓取演示。",
                     "Try Vertical lift in Physics, then press Run."));
        button(row(881, 0, 4), tr("重新居中", "Recenter"), Action::Center, 0, Style::Key, 33);
        button(row(881, 1, 4),
               m.dockRight ? tr("菜单移到左侧", "Dock left") : tr("菜单移到右侧", "Dock right"),
               Action::DockSide, 0, Style::Key, 32);
        button(row(881, 2, 4), tr("English", "简体中文"), Action::Language, 0, Style::Key, 33);
        page(row(881, 3, 4), tr("输入设备", "Inputs"), Page::Devices, Style::Key, 33);
    }
    return sheet;
}
} // namespace pr
