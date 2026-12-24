# -*- coding: utf-8 -*-
"""强制浅色配色（避免 Windows 深色模式影响原生 PySide6 界面）。"""


def apply_light_color_scheme(app):
    """强制 Qt 使用浅色配色，避免 Windows 深色模式导致原生控件/窗口配色错乱。

    仅调整颜色方案与调色板，不改变控件风格（不强制 Fusion），也不引入 QSS。
    在任何窗口创建前调用一次即可；兼容 Qt 6.8+ / 旧版 PySide6。
    """
    try:
        from PySide6 import QtCore, QtGui

        hints = app.styleHints()
        if hasattr(hints, "setColorScheme"):
            try:
                hints.setColorScheme(QtCore.Qt.ColorScheme.Light)
            except Exception:
                pass

        pal = app.palette()
        QPalette = QtGui.QPalette
        QColor = QtGui.QColor
        roles = {
            QPalette.ColorRole.Window: "#F0F0F0",
            QPalette.ColorRole.WindowText: "#000000",
            QPalette.ColorRole.Base: "#FFFFFF",
            QPalette.ColorRole.AlternateBase: "#F7F7F7",
            QPalette.ColorRole.ToolTipBase: "#FFFFFF",
            QPalette.ColorRole.ToolTipText: "#000000",
            QPalette.ColorRole.Text: "#000000",
            QPalette.ColorRole.Button: "#F0F0F0",
            QPalette.ColorRole.ButtonText: "#000000",
            QPalette.ColorRole.BrightText: "#FFFFFF",
            QPalette.ColorRole.Link: "#0066CC",
            QPalette.ColorRole.Highlight: "#0078D7",
            QPalette.ColorRole.HighlightedText: "#FFFFFF",
        }
        try:
            roles[QPalette.ColorRole.PlaceholderText] = "#808080"
        except Exception:
            pass
        for role, color in roles.items():
            pal.setColor(role, QColor(color))
        for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text,
                     QPalette.ColorRole.ButtonText):
            pal.setColor(QPalette.ColorGroup.Disabled, role, QColor("#787878"))
        app.setPalette(pal)
    except Exception:
        pass
