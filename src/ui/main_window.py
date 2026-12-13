#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Main window of DataPrism with macOS aesthetics
DataPrism 的主窗口，采用 macOS 美学设计
"""

import json
import os
from collections import OrderedDict, deque
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QEvent, QIODevice, QSaveFile, QSize, Qt, QThread, QThreadPool, QTimer, Signal
from PySide6.QtGui import QIcon, QKeySequence, QPixmap, QShortcut, QTransform
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressDialog,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from src import __version__
from src.core.config import get_config
from src.core.exif_worker import ExifToolWorker
from src.core.metadata_parser import MetadataParser
from src.core.photo_model import PhotoDataModel
from src.core.task_scheduler import submit_preview, trim_cache
from src.core.thumbnail_worker import ThumbnailWorker
from src.ui.borderless_delegate import BorderlessDelegate
from src.ui.borderless_style import BorderlessStyle
from src.ui.borderless_table_view import BorderlessTableView
from src.ui.metadata_editor_dialog import MetadataEditorDialog
from src.ui.qt_language import sync_qt_language
from src.ui.settings_dialog import SettingsDialog
from src.ui.style_manager import StyleManager
from src.utils.i18n import get_current_language, toggle_language, tr
from src.utils.logger import get_logger
from src.utils.resource_mgr import get_resource_path

logger = get_logger('DataPrism.MainWindow')


class HistoryComboBox(QComboBox):
    """
    Subclass to prevent popup closing when context menu is opened.
    防止上下文菜单打开时关闭弹出窗口的子类。
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self._skip_hide = False
        # Install event filter on view and viewport to catch clicks early
        # 在视图和视口上安装事件过滤器以尽早捕获点击
        self.view().installEventFilter(self)
        self.view().viewport().installEventFilter(self)
        
    def editor(self):
        """可编辑历史框 / Require an editable combo."""
        editor = self.lineEdit()
        if editor is None:
            raise RuntimeError("History combo must be editable")
        return editor

    def hidePopup(self):
        if self._skip_hide:
            return
        super().hidePopup()
        
    def set_skip_hide(self, skip: bool):
        self._skip_hide = skip

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.MouseButtonPress:
            if event.button() == Qt.MouseButton.RightButton:
                self._skip_hide = True
        return super().eventFilter(obj, event)


class MainWindow(QMainWindow):
    """Main application window / 主应用窗口"""

    start_exif_read = Signal(list)
    start_batch_write = Signal(list)
    start_single_write = Signal(str, dict, dict)

    def __init__(self):
        """Initialize main window / 初始化主窗口"""
        super().__init__()
        sync_qt_language()
        self.setWindowTitle("DataPrism")
        
        # Set Application Icon / 设置应用图标
        icon_path = get_resource_path(os.path.join("src", "resources", "app_icon.png"))
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))
            
        area = self.screen().availableGeometry()
        self.resize(min(1200, area.width() - 32), min(800, area.height() - 64))
        self.model = PhotoDataModel(self)
        self.supported_ext = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".dng"}
        self.progress_dialog = None  # Progress dialog instance
        self._is_refreshing = False  # Guard for redundant reads / 刷新防抖锁
        self.threadpool = QThreadPool.globalInstance() # Shared pool for IO tasks / 共享线程池
        self._loading_thumbnails = {} # {file_path: PhotoItem}
        self._read_queue = deque()
        self._jobs = {}
        self._activity = deque(maxlen=500)
        self._pending_single = 0
        self._drafts = {}
        self._save_shortcut = QShortcut(QKeySequence.StandardKey.Save, self)
        self._save_shortcut.activated.connect(self._save_now)
        self._closing = False
        self._previews = OrderedDict()
        self._setup_worker()
        self.setup_ui()

    def setup_ui(self):
        """Setup UI components with macOS aesthetics / 设置 UI 组件，采用 macOS 美学"""
        # Create central widget and main layout
        # 创建中央组件和主布局
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)  # Remove margins for clean look
        # 移除边距以获得简洁外观
        
        # Left sidebar - Filters and presets
        # 左侧栏 - 过滤器和预设
        left_widget = QWidget()
        left_widget.setObjectName("Sidebar")
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(16, 16, 16, 16)
        left_layout.setSpacing(10)
        
        left_layout.addSpacing(2)
        
        # Metadata Import button (Moved to TOP) / 导入元数据按钮（移至顶部）
        self.json_import_btn = QPushButton(f"{tr('Import Metadata')}")
        self.json_import_btn.setFixedHeight(38)
        self.json_import_btn.setStyleSheet(StyleManager.get_button_style())
        self.json_import_btn.clicked.connect(self.import_metadata)
        left_layout.addWidget(self.json_import_btn)
        self.template_btn = QPushButton()
        self.template_btn.setStyleSheet(StyleManager.get_button_style("ghost"))
        menu = QMenu(self.template_btn)
        self.excel_template_action = menu.addAction("", lambda: self.save_metadata_template("xlsx"))
        self.json_template_action = menu.addAction("", lambda: self.save_metadata_template("json"))
        self.template_btn.setMenu(menu)
        left_layout.addWidget(self.template_btn)
        
        left_layout.addSpacing(2)
        
        # Quick Write Section (Now below Import) / 一键写入区域（现在位于导入下方）
        self.sidebar_title = QLabel(tr("Quick Write"))
        self.sidebar_title.setObjectName("SidebarTitle")
        left_layout.addWidget(self.sidebar_title)
        
        self.quick_camera_make = QLineEdit()
        self.quick_camera_make.setPlaceholderText(tr("Camera Make"))
        
        # Smart History Comboboxes / 智能历史组合框
        self.quick_camera_model = HistoryComboBox()
        self.quick_camera_model.setEditable(True)
        self.quick_camera_model.editor().setPlaceholderText(tr("Camera Model"))
        # self.quick_camera_model.setInsertPolicy(QComboBox.NoInsert) # Manually handled / 手动处理
        
        self.quick_lens_make = QLineEdit()
        self.quick_lens_make.setPlaceholderText(tr("Lens Make"))
        
        self.quick_lens_model = HistoryComboBox()
        self.quick_lens_model.setEditable(True)
        self.quick_lens_model.editor().setPlaceholderText(tr("Lens Model"))
        
        self.quick_focal = QLineEdit()
        self.quick_focal.setPlaceholderText(tr("Focal Length"))
        self.quick_focal_35mm = QLineEdit()
        self.quick_focal_35mm.setPlaceholderText(tr("Focal Length (35mm)"))
        
        self.quick_film = HistoryComboBox()
        self.quick_film.setEditable(True)
        self.quick_film.editor().setPlaceholderText(tr("Film Stock"))
        
        # Initialize History / 初始化历史记录
        self._init_quick_write_history()
        
        for edit in [self.quick_camera_make, self.quick_camera_model, self.quick_lens_make, self.quick_lens_model, self.quick_focal, self.quick_focal_35mm, self.quick_film]:
            edit.setStyleSheet(StyleManager.get_input_style().replace("padding: 8px 12px;", "padding: 6px 10px; font-size: 13px;"))
            left_layout.addWidget(edit)

        # Connect auto-fill signals / 连接自动填充信号
        self.quick_camera_model.currentTextChanged.connect(self._on_camera_model_changed)
        self.quick_lens_model.currentTextChanged.connect(self._on_lens_model_changed)
            
        btn_layout = QVBoxLayout()
        btn_layout.setSpacing(8)
        
        self.quick_apply_btn = QPushButton(tr("Apply to All"))
        self.quick_apply_btn.setMinimumHeight(36)
        self.quick_apply_btn.setStyleSheet(StyleManager.get_button_style(tier='secondary'))
        self.quick_apply_btn.clicked.connect(self.on_quick_apply)
        
        self.quick_apply_selected_btn = QPushButton(tr("Apply to Selected"))
        self.quick_apply_selected_btn.setMinimumHeight(36)
        self.quick_apply_selected_btn.setStyleSheet(StyleManager.get_button_style(tier='primary'))
        self.quick_apply_selected_btn.clicked.connect(self.on_quick_apply_selected)
        
        btn_layout.addWidget(self.quick_apply_selected_btn)
        btn_layout.addWidget(self.quick_apply_btn)
        left_layout.addLayout(btn_layout)
        
        left_layout.addStretch()

        # Bottom Controls (Settings & Language) / 底部控制件（设置与语言）
        bottom_ctrl_layout = QHBoxLayout()
        bottom_ctrl_layout.setSpacing(8)
        
        # Settings button / 设置按钮
        self.settings_btn = QPushButton("⚙")
        self.settings_btn.setFixedSize(40, 32)
        self.settings_btn.setStyleSheet(StyleManager.get_button_style(tier='secondary').replace("padding: 10px 18px;", "padding: 0; font-size: 18px;"))
        self.settings_btn.setToolTip(tr("Settings"))
        self.settings_btn.clicked.connect(self.show_settings)
        
        # Language toggle button / 语言切换按钮
        self.lang_btn = QPushButton(tr("EN") if get_current_language() == 'zh' else tr("中"))
        self.lang_btn.setFixedSize(40, 32)
        self.lang_btn.setStyleSheet(StyleManager.get_button_style(tier='secondary').replace("padding: 10px 18px;", "padding: 4px 8px;"))
        self.lang_btn.clicked.connect(self.toggle_language)
        
        # About button / 关于按钮
        self.about_btn = QPushButton("ℹ")
        self.about_btn.setFixedSize(40, 32)
        self.about_btn.setStyleSheet(StyleManager.get_button_style(tier='secondary').replace("padding: 10px 18px;", "padding: 0; font-size: 16px; font-weight: bold;"))
        self.about_btn.setToolTip(tr("About"))
        self.about_btn.clicked.connect(self.show_about)
        
        bottom_ctrl_layout.addStretch()
        bottom_ctrl_layout.addWidget(self.settings_btn)
        bottom_ctrl_layout.addWidget(self.lang_btn)
        bottom_ctrl_layout.addWidget(self.about_btn)
        bottom_ctrl_layout.addStretch()
        left_layout.addLayout(bottom_ctrl_layout)
        left_widget.setMaximumWidth(272)
        left_widget.setMinimumWidth(202)
        
        # Main content area - Grid/List view
        # 主内容区域 - 网格/列表视图
        center_widget = QWidget()
        center_layout = QVBoxLayout(center_widget)
        
        # Top bar with buttons / 顶部栏按钮
        top_bar = QHBoxLayout()
        top_bar.setSpacing(12)
        center_layout.setContentsMargins(18, 16, 18, 14)
        center_layout.setSpacing(12)
        top_bar.setContentsMargins(0, 2, 0, 2)

        self.browse_btn = QPushButton(tr("Add Photos"))
        self.browse_btn.setFixedHeight(38)
        self.browse_btn.setStyleSheet(StyleManager.get_button_style("primary"))
        self.browse_btn.clicked.connect(self.browse_files)
        top_bar.addWidget(self.browse_btn)
        
        # Refresh button
        self.refresh_btn = QPushButton(f"{tr('Refresh EXIF')}")
        self.refresh_btn.setFixedHeight(38)
        self.refresh_btn.setStyleSheet(StyleManager.get_button_style())
        self.refresh_btn.clicked.connect(self.refresh_exif)
        top_bar.addWidget(self.refresh_btn)
        
        top_bar.addStretch()
        
        self.photo_count = QLabel()
        self.photo_count.setStyleSheet(f"color: {StyleManager.c('text_secondary')}; font-size: 12px;")
        top_bar.addWidget(self.photo_count)
        center_layout.addLayout(top_bar)
        
        self.table_view = BorderlessTableView()
        self.table_view.setModel(self.model)
        self.table_layout = center_layout
        center_layout.addWidget(self.table_view, stretch=0)

        # Placeholder (Below headers when empty) / 占位符（空态时在表头下方）
        self.placeholder = QPushButton()
        self.placeholder.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.placeholder.setCursor(Qt.CursorShape.PointingHandCursor)
        self.placeholder.setStyleSheet(f"""
            QPushButton {{ background: transparent; border: 1px solid transparent; padding: 0; }}
            QPushButton:hover, QPushButton:focus {{ border-color: {StyleManager.c("accent")}; }}
            QPushButton:pressed {{ background: {StyleManager.c("bg_sidebar")}; }}
        """)
        self.placeholder.clicked.connect(self.browse_btn.click)
        empty = QVBoxLayout(self.placeholder)
        empty.setSpacing(12)
        empty.addStretch()
        illustration = QLabel()
        illustration.setPixmap(QIcon(get_resource_path("src/resources/empty.svg")).pixmap(QSize(136, 96)))
        empty.addWidget(illustration, alignment=Qt.AlignmentFlag.AlignCenter)
        self.empty_title = QLabel()
        self.empty_title.setStyleSheet("font-size: 21px; font-weight: 600;")
        empty.addWidget(self.empty_title, alignment=Qt.AlignmentFlag.AlignCenter)
        formats = QLabel("JPEG   ·   PNG   ·   TIFF   ·   DNG")
        formats.setStyleSheet(f"color: {StyleManager.c('text_secondary')}; font-size: 12px;")
        empty.addWidget(formats, alignment=Qt.AlignmentFlag.AlignCenter)
        for label in (illustration, self.empty_title, formats):
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        empty.addStretch()
        center_layout.addWidget(self.placeholder, stretch=1)

        self.console_card = QWidget()
        self.console_card.setObjectName("ConsoleCard")
        self.console_card.setStyleSheet(f"""
            QWidget#ConsoleCard {{
                background-color: {StyleManager.c("bg_sidebar")};
                border-top: 1px solid {StyleManager.COLOR_BORDER};
            }}
        """)
        self.console_card.setFixedHeight(112)
        console_layout = QVBoxLayout(self.console_card)
        console_layout.setContentsMargins(15, 10, 15, 10)
        
        self.console_title = QLabel(tr("Process Status"))
        self.console_title.setStyleSheet(f"color: {StyleManager.COLOR_TEXT_SECONDARY}; font-size: 13px; font-weight: 600;")
        console_header = QHBoxLayout()
        console_header.addWidget(self.console_title)
        console_header.addStretch()
        self.activity_toggle = QPushButton("−")
        self.activity_toggle.setFixedSize(30, 22)
        self.activity_toggle.setStyleSheet("padding: 0; font-size: 16px;")
        self.activity_toggle.clicked.connect(self._toggle_activity)
        console_header.addWidget(self.activity_toggle)
        console_layout.addLayout(console_header)
        
        self.log_console = QPlainTextEdit()
        self.log_console.setReadOnly(True)
        self.log_console.setMaximumBlockCount(500)
        self.log_console.setFrameShape(QPlainTextEdit.Shape.NoFrame)
        self.log_console.setStyleSheet(f"""
            QPlainTextEdit {{
                background: transparent;
                color: {StyleManager.c("text_secondary")};
                font-family: {StyleManager.FONT_FAMILY_MONO};
                font-size: 12px;
                line-height: 1.5;
            }}
        """)
        console_layout.addWidget(self.log_console)
        center_layout.addWidget(self.console_card)

        header = self.table_view.horizontalHeader()
        # Enable interactive column resizing and stretch last section
        # 启用交互式列宽调整并拉伸最后一列
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setStretchLastSection(True)
        header.setHighlightSections(False)
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        
        # CRITICAL: Disable all visual separators / 关键：禁用所有视觉分隔符
        header.setSectionsClickable(False)  # Disable section interaction / 禁用区块交互
        header.setSectionsMovable(False)    # Disable section reordering / 禁用区块重排
        header.setMinimumSectionSize(60)    # Minimum width for readability / 最小宽度以保证可读性
        
        # 工业级交互式布局：允许手动调整所有列宽
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        
        # Enable Column Customization via Context Menu / 启用列自定义右键菜单
        header.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        header.customContextMenuRequested.connect(self._on_header_context_menu)
        
        # Apply initially loaded column visibility / 应用初始加载的列可见性
        self._apply_column_visibility()
        
        # Initial smart sizing: Set sensible starting widths for columns
        # 初始智能调宽：设置合理的起始宽度，防止关键信息被截断
        header.resizeSection(0, 150)  # File / 文件名
        header.resizeSection(10, 160) # Film Stock / 胶卷型号 (Fix truncation)
        header.resizeSection(11, 200) # Location / 位置
        header.resizeSection(12, 164)
        for column, width in enumerate((170, 130, 270, 130, 240), start=13):
            header.resizeSection(column, width)
        
        # For technical parameters, use a balanced medium width
        # 对于技术参数，使用均衡的适中宽度
        for i in [1, 2, 3, 4, 5, 6, 7, 8, 9]:
            header.resizeSection(i, 126 if i <= 4 or i == 9 else 92)
        
        # Stretch last section to utilize remaining horizontal space
        # 拉伸最后一列以利用剩余的水平空间
        header.setStretchLastSection(True)
        
        self.table_view.verticalHeader().setVisible(False)
        self.table_view.verticalHeader().setDefaultSectionSize(40)  # Breathable row height
        self.table_view.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.table_view.setAlternatingRowColors(True)
        self.table_view.setShowGrid(False)
        self.table_view.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.table_view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table_view.customContextMenuRequested.connect(self.show_context_menu)
        
        # CRITICAL: Disable frame and all visual artifacts
        self.table_view.setFrameShape(QTableView.Shape.NoFrame)
        self.table_view.setFrameShadow(QTableView.Shadow.Plain)
        self.table_view.setLineWidth(0)
        self.table_view.setMidLineWidth(0)
        
        # Ultra-precision style sync handled via StyleManager CSS
        # 顶级视觉同步已由 StyleManager CSS 统一接管
        self.table_view.setStyleSheet(StyleManager.get_table_style())
        
        # Apply custom style to disable Qt's selection border rendering
        self.table_view.setStyle(BorderlessStyle())
        
        # Apply custom borderless delegate
        self.borderless_delegate = BorderlessDelegate(self)
        self.table_view.setItemDelegate(self.borderless_delegate)
        
        # Connect selection changed / 连接选择变化
        self.table_view.selectionModel().selectionChanged.connect(self.on_selection_changed)
        # 右侧检查器面板
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(12, 16, 12, 16)
        right_layout.setSpacing(10)
        
        self.inspector_title = QLabel(tr("Inspector"))
        self.inspector_title.setStyleSheet("font-size: 16px; font-weight: 600; padding: 6px 0;")
        right_layout.addWidget(self.inspector_title)
        # 1. Thumbnail Card (置顶 - 强化居中黑盒设计)
        self.thumb_card = QWidget()
        self.thumb_card.setObjectName("CinemaBox")
        # Must fit within the 300px sidebar / 必须适配 300px 的侧边栏
        self.thumb_card.setFixedSize(280, 184)
        # Force black background and border / 强制黑色背景与边框
        self.thumb_card.setStyleSheet(f"""
            QWidget#CinemaBox {{
                background-color: #0E1013;
                border: 1px solid {StyleManager.c("border")};
                border-radius: 4px;
            }}
        """)
        
        thumb_vbox = QVBoxLayout(self.thumb_card)
        thumb_vbox.setContentsMargins(0, 0, 0, 0)
        
        self.thumb_label = QLabel()
        self.thumb_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumb_label.setStyleSheet("border: none; background: transparent; color: #AAB3BE;")
        # Fix size to container to let AlignCenter do its job
        # 锁定到容器尺寸，让内部的 AlignCenter 真正发挥居中作用
        self.thumb_label.setFixedSize(280, 184)
        thumb_vbox.addWidget(self.thumb_label)
        
        # Center the box itself in the right layout
        right_layout.addWidget(self.thumb_card, alignment=Qt.AlignmentFlag.AlignCenter)
        
        # 2. Rotation Controls (独立布局 - 移出卡片以获得更多呼吸感)
        rotate_layout = QHBoxLayout()
        rotate_layout.setContentsMargins(0, 0, 0, 0)
        rotate_layout.setSpacing(15)
        
        # Reinforce with injected CSS to override StyleManager defaults
        # 使用注入式 CSS 强制覆盖 StyleManager 的默认字号，确保加粗加大 (Ultra-Bold 900)
        btn_style_base = StyleManager.get_button_style('secondary')
        large_icon_css = " QPushButton { font-size: 20px; font-weight: 500; padding: 2px; } "
        
        self.rotate_ccw_btn = QPushButton("↺")
        self.rotate_ccw_btn.setToolTip(tr("Rotate Left"))
        self.rotate_ccw_btn.setFixedSize(48, 34) # Refined minimalist size
        self.rotate_ccw_btn.setStyleSheet(btn_style_base + large_icon_css)
        self.rotate_ccw_btn.clicked.connect(lambda: self.rotate_photo(-90))
        
        self.rotate_cw_btn = QPushButton("↻")
        self.rotate_cw_btn.setToolTip(tr("Rotate Right"))
        self.rotate_cw_btn.setFixedSize(48, 34) # Refined minimalist size
        self.rotate_cw_btn.setStyleSheet(btn_style_base + large_icon_css)
        self.rotate_cw_btn.clicked.connect(lambda: self.rotate_photo(90))
        
        rotate_layout.addStretch()
        rotate_layout.addWidget(self.rotate_ccw_btn)
        rotate_layout.addWidget(self.rotate_cw_btn)
        rotate_layout.addStretch()
        
        right_layout.addLayout(rotate_layout)

        
        




        
        
        # Exposure Section with LCD-style Panels
        exposure_card = QWidget()
        exposure_card.setObjectName("Card")
        exposure_card.setStyleSheet(StyleManager.get_card_style())
        exposure_card_layout = QVBoxLayout(exposure_card)
        
        self.exposure_label = QLabel(tr("Digital Back Display"))
        self.exposure_label.setStyleSheet("font-size: 13px; font-weight: 600;")
        exposure_card_layout.setContentsMargins(12, 10, 12, 12)
        exposure_card_layout.addWidget(self.exposure_label)
        
        lcd_container = QHBoxLayout()
        lcd_container.setContentsMargins(0, 2, 0, 0)
        lcd_container.setSpacing(8)
        
        def create_lcd_panel(label_text, object_name_suffix):
            panel = QWidget()
            panel.setObjectName("LCDPanel")
            p_layout = QVBoxLayout(panel)
            p_layout.setContentsMargins(12, 10, 12, 10)
            p_layout.setSpacing(4)
            
            lbl = QLabel(label_text)
            lbl.setObjectName(f"LCDLabel_{object_name_suffix}")
            p_layout.addWidget(lbl, alignment=Qt.AlignmentFlag.AlignCenter)
            
            val = QLabel("--")
            val.setObjectName(f"LCDValue_{object_name_suffix}")
            p_layout.addWidget(val, alignment=Qt.AlignmentFlag.AlignCenter)
            return panel, lbl, val

        ap_panel, self.ap_title_label, self.info_aperture = create_lcd_panel(tr("Aperture"), "Ap")
        sh_panel, self.sh_title_label, self.info_shutter = create_lcd_panel(tr("Shutter"), "Sh")
        iso_panel, self.iso_title_label, self.info_iso = create_lcd_panel(tr("ISO"), "Iso")
        
        lcd_container.addWidget(ap_panel, 1)
        lcd_container.addWidget(sh_panel, 1)
        lcd_container.addWidget(iso_panel, 1)
        
        exposure_card_layout.addLayout(lcd_container)
        
        # Apply LCD styles globally to the card for optimal cascading
        # 在 Card 层级统一应用 LCD 样式以获得最佳层叠效果
        exposure_card.setStyleSheet(StyleManager.get_card_style() + StyleManager.get_lcd_style())
        right_layout.addWidget(exposure_card)
        
        # 3. Basic Info Section (底部的元数据细节)
        basic_card = QWidget()
        basic_card.setObjectName("Card")
        basic_card.setStyleSheet(StyleManager.get_card_style())
        basic_card_layout = QVBoxLayout(basic_card)
        basic_card_layout.setContentsMargins(15, 12, 15, 15)
        
        self.basic_label = QLabel(tr("Basic Info"))
        self.basic_label.setStyleSheet("font-size: 13px; font-weight: 600;")
        basic_card_layout.addWidget(self.basic_label)

        self.info_file = QLabel("--")
        self.info_camera_make = QLabel("--")
        self.info_camera_model = QLabel("--")
        self.info_lens_make = QLabel("--")
        self.info_lens_model = QLabel("--")
        self.info_film = QLabel("--")
        self.info_focal_native = QLabel("--")
        self.info_focal_35mm = QLabel("--")
        self.extra_details = {
            key: (QLabel(tr(key)), QLabel("--"))
            for key in ("RollName", "FrameNumber", "Coordinates", "GPSAltitude", "Notes")
        }
        self.info_location = QLabel("--")
        self.info_date = QLabel("--")
        self.info_status = QLabel("--")
        
        # High-end technical monospace style / 高端技术等宽字体样式
        value_style = f"color: {StyleManager.COLOR_TEXT_PRIMARY}; font-size: {StyleManager.FONT_SIZE_SMALL}; font-family: {StyleManager.FONT_FAMILY_MONO};"
        for lbl in [self.info_file, self.info_camera_make, self.info_camera_model, self.info_lens_make, self.info_lens_model, self.info_film, self.info_focal_native, self.info_focal_35mm, self.info_location, self.info_date, self.info_status, *(v for _, v in self.extra_details.values())]:
            lbl.setStyleSheet(value_style)
            lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            lbl.setTextFormat(Qt.TextFormat.PlainText)
            lbl.setWordWrap(True)
            # Allow vertical expansion for wrapped text / 允许换行文本垂直扩展
            lbl.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
        
        # Label style / 标签样式
        label_style = f"color: {StyleManager.COLOR_TEXT_SECONDARY}; font-size: {StyleManager.FONT_SIZE_TINY}; font-weight: {StyleManager.FONT_WEIGHT_MEDIUM}; letter-spacing: 0.5px;"
        # Use GridLayout instead of FormLayout for better control over wrapping/height
        # 使用网格布局代替表单布局，以更好地控制换行/高度
        grid = QGridLayout()
        grid.setVerticalSpacing(6)
        grid.setContentsMargins(0, 10, 0, 0)
        grid.setColumnStretch(1, 1) # Allow value column to expand / 允许值列扩展

        row = 0
        def add_row(label, value):
            nonlocal row
            # Label aligns top-left to handle multi-line string values gracefully
            # 标签左上对齐，以优雅地处理多行字符串值
            grid.addWidget(label, row, 0, alignment=Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
            grid.addWidget(value, row, 1)
            
            # Apply label style directly here
            label.setStyleSheet(label_style)
            row += 1

        self.file_label = QLabel(tr("File:"))
        self.camera_make_label = QLabel(tr("Camera Make:"))
        self.camera_model_label = QLabel(tr("Camera Model:"))
        self.lens_make_label = QLabel(tr("Lens Make:"))
        self.lens_model_label = QLabel(tr("Lens Model:"))
        self.film_label = QLabel(tr("Film Stock:"))
        self.focal_native_label = QLabel(tr("Focal Length:"))
        self.focal_35mm_label = QLabel(tr("Focal Length (35mm):"))
        self.location_label = QLabel(tr("Location:"))
        self.date_label = QLabel(tr("Date:"))
        self.status_label = QLabel(tr("Status:"))

        add_row(self.file_label, self.info_file)
        add_row(*self.extra_details["RollName"])
        add_row(*self.extra_details["FrameNumber"])
        add_row(self.camera_make_label, self.info_camera_make)
        add_row(self.camera_model_label, self.info_camera_model)
        add_row(self.lens_make_label, self.info_lens_make)
        add_row(self.lens_model_label, self.info_lens_model)
        add_row(self.film_label, self.info_film)
        add_row(self.focal_native_label, self.info_focal_native)
        add_row(self.focal_35mm_label, self.info_focal_35mm)
        add_row(self.location_label, self.info_location)
        for key in ("Coordinates", "GPSAltitude", "Notes"):
            add_row(*self.extra_details[key])
        add_row(self.date_label, self.info_date)
        add_row(self.status_label, self.info_status)
        
        basic_card_layout.addLayout(grid)
        right_layout.addWidget(basic_card)
        right_layout.addStretch()
        
        inspector = QScrollArea()
        inspector.setWidgetResizable(True)
        inspector.setFrameShape(QScrollArea.Shape.NoFrame)
        inspector.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inspector.setFixedWidth(316)
        inspector.setWidget(right_widget)
        inspector.setStyleSheet(f"QScrollArea, QScrollArea > QWidget > QWidget {{ background: {StyleManager.c('bg_sidebar')}; }}")
        
        # Add sections to main layout with splitter for resizing
        # 使用分割条添加到主布局以支持调整大小
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(left_widget)
        splitter.addWidget(center_widget)
        splitter.addWidget(inspector)
        splitter.setCollapsible(0, False)
        splitter.setCollapsible(1, False)
        splitter.setCollapsible(2, False)
        
        splitter.setSizes([220, 664, 316])
        splitter.setStretchFactor(1, 1)
        
        main_layout.addWidget(splitter)
        
        # Apply global styles from StyleManager
        self.setStyleSheet(StyleManager.get_main_style() + StyleManager.get_sidebar_style())

        # Initialize layout state / 初始化布局状态
        self.refresh_ui()

    def _toggle_activity(self):
        expand = self.log_console.isHidden()
        self.log_console.setVisible(expand)
        self.console_card.setFixedHeight(112 if expand else 44)
        self.activity_toggle.setText("−" if expand else "+")
        self.activity_toggle.setToolTip(tr("Hide activity") if expand else tr("Show activity"))

    def on_files_dropped(self, file_paths: list[str]):
        """Callback when files are imported / 当文件被导入时的回调"""
        unique_files = self.model.add_photos(file_paths)
        if unique_files:
            self.queue_exif_read(unique_files)
            self.add_log("Imported {count} file(s).", count=len(unique_files))
        
        # Update layout factors
        self._update_layout_factors()
        logger.info(f"Imported {len(unique_files)} files")

    def _update_layout_factors(self):
        """Adjust stretch based on photo count / 根据照片数量调整拉伸系数"""
        total = self.model.rowCount()
        is_empty = (total == 0)
        self.placeholder.setVisible(is_empty)
        
        self.table_view.setVisible(not is_empty)
        self.table_layout.setStretch(1, 1)
        self.refresh_btn.setEnabled(not is_empty)
        self.quick_apply_btn.setEnabled(not is_empty)
        self.json_import_btn.setEnabled(not is_empty)
        self._update_selection_state()

    def _update_selection_state(self):
        total = self.model.rowCount()
        count = len(self.table_view.selectionModel().selectedRows())
        self.photo_count.setText(tr("Photos: {count} · Selected: {selected}", count=total, selected=count))
        for button in (self.quick_apply_selected_btn, self.rotate_ccw_btn, self.rotate_cw_btn):
            button.setEnabled(bool(count))

    # --- File dialog import / 通过对话框导入 ---
    def browse_files(self):
        """Open file dialog to import images / 打开文件对话框导入图像"""
        from src.core.config import get_config
        cfg = get_config()
        last_path = cfg.get('last_import_path', '')
        
        filters = tr("Images (*.jpg *.jpeg *.png *.tif *.tiff *.dng)")
        files, _ = QFileDialog.getOpenFileNames(self, tr("Select photos"), last_path, filters)
        if files:
            # Save the directory of the first file / 保存第一个文件所在的目录
            new_path = str(Path(files[0]).parent)
            cfg.set('last_import_path', new_path)
            self.on_files_dropped(files)

    def show_settings(self):
        """Show settings dialog / 显示设置对话框"""
        self._flush_edits()
        dialog = SettingsDialog(self)
        if dialog.exec():
            self.add_log("Settings updated")

    def show_about(self):
        """Show about dialog / 显示关于对话框"""
        QMessageBox.about(
            self,
            tr("About DataPrism"),
            tr("DataPrism v{version}\nA professional EXIF metadata editor.", version=__version__)
        )

    # --- Worker wiring / 工作者连接 ---
    def _setup_worker(self):
        """Initialize ExifTool worker thread / 初始化 ExifTool 工作线程"""
        self.worker = ExifToolWorker()
        self.worker_thread = QThread(self)
        self.worker.moveToThread(self.worker_thread)

        # Connect signals
        self.worker.read_finished.connect(self.on_exif_read_results)
        self.worker.write_finished.connect(self.on_exif_write_results)
        self.worker.error_occurred.connect(self.on_exif_error)
        self.worker.progress.connect(self.on_exif_progress)
        self.worker.log_message.connect(self.add_log)
        
        self.start_exif_read.connect(self.worker.read_exif)
        self.start_batch_write.connect(self.worker.batch_write_exif)
        self.start_single_write.connect(self.worker.write_exif)
        
        # Connect model signals for inline editing via MainWindow delegator
        # 通过 MainWindow 委托信号连接模型的内联编辑
        self.model.dataChangedForWrite.connect(self._submit_single)
        self.worker.write_finished.connect(self._on_batch_write_complete)

    def _submit_single(self, path, fields):
        """单项写入入队 / Queue inline edits."""
        if self._closing:
            return
        if path not in self._drafts:
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.timeout.connect(lambda: self._flush_path(path))
            self._drafts[path] = (timer, {}, self.worker.options())
        timer, changes, _ = self._drafts[path]
        changes.update(fields)
        timer.start(300)
        photo = self.model.lookup(path)
        if photo:
            photo.pending = True
            photo.status = "pending_save"
            self._refresh_inspector()

    def _save_now(self):
        self.table_view.setFocus()
        self._flush_edits()

    def _flush_edits(self):
        for path in list(self._drafts):
            self._flush_path(path)

    def _flush_path(self, path):
        timer, fields, options = self._drafts.pop(path)
        timer.stop()
        timer.deleteLater()
        photo = self.model.lookup(path)
        if photo:
            photo.pending = False
            photo.saving += 1
            photo.status = "saving"
            self._refresh_inspector()
        self._pending_single += 1
        if not self.worker_thread.isRunning():
            self.worker_thread.start()
        self.start_single_write.emit(path, fields, options)

    def queue_exif_read(self, file_paths: list[str], show_progress: bool = False, silent: bool = False):
        """Queue EXIF read in worker thread / 在工作线程中排队读取 EXIF
        
        Args:
            file_paths: List of file paths to read / 要读取的文件路径列表
            show_progress: Whether to show progress dialog / 是否显示进度对话框
            silent: Whether to suppress logging (useful for background refreshes) / 是否抑制日志记录（对后台刷新很有用）
        """
        if not file_paths:
            return
            
        if self._closing:
            return
        self._flush_edits()
        self._read_queue.append([(p, self.model.lookup(p)) for p in file_paths])
        self._is_refreshing = True
        # Show progress dialog if requested
        if show_progress and not self.progress_dialog:
            self.progress_dialog = QProgressDialog(
                tr("Reading EXIF data..."),
                "",
                0,
                100,
                self
            )
            self.progress_dialog.setCancelButton(None)
            self.progress_dialog.setWindowModality(Qt.WindowModality.WindowModal)
            self.progress_dialog.setWindowTitle(tr("Refresh EXIF"))
            self.progress_dialog.show()
        
        if not self.worker_thread.isRunning():
            self.worker_thread.start()
        
        self.start_exif_read.emit(file_paths)

    def on_exif_read_results(self, results: dict):
        """每个读请求均有终态 / Finish even after partial reads."""
        targets = self._read_queue.popleft() if self._read_queue else [(p, self.model.lookup(p)) for p in results]
        self._is_refreshing = bool(self._read_queue)
        if not self._is_refreshing and self.progress_dialog:
            self.progress_dialog.close()
            self.progress_dialog.deleteLater()
            self.progress_dialog = None
        self.model.apply_updates(
            (path, results.get(path), None)
            for path, photo in targets if photo is self.model.lookup(path)
        )
        self._refresh_inspector()
        self._finish_close()

    def on_exif_write_results(self, result: dict):
        """单项写入结果 / Refresh after inline changes."""
        if result.get("batch_write"):
            return
        self._pending_single = max(0, self._pending_single - 1)
        self._apply_results([result])
        self._finish_close()

    def _apply_results(self, results):
        """只确认已核对的文件 / Commit only verified rows."""
        for item in results:
            if item.get("message") or item["status"] != "success":
                logger.warning("Write result %s for %s: %s", item["status"], item["file"], item.get("message"))
                self.add_log(item["status"], path=item["file"], details=True)
        self.model.apply_updates((item["file"], item.get("metadata"), item["status"]) for item in results)
        self._refresh_inspector()

    def on_exif_progress(self, progress: int):
        """Handle progress update / 处理进度更新
        
        Args:
            progress: Progress percentage (0-100) / 进度百分比 (0-100)
        """
        if self.progress_dialog and self._is_refreshing:
            self.progress_dialog.setValue(min(progress, 99))

    def on_exif_error(self, error_msg: str):
        """Handle worker errors / 处理工作线程错误"""
        logger.error(f"EXIF worker error: {error_msg}")
        self.add_log("error", details=True)

    def on_selection_changed(self, *_):
        """Update inspector when selection changes / 选择变化时更新检查器"""
        self._update_selection_state()
        self._refresh_inspector()

    def _refresh_inspector(self):
        """Refresh inspector panel based on current selection / 根据当前选择刷新检查器"""
        selection = self.table_view.selectionModel().selectedRows()
        if not selection:
            self.info_file.setText("-")
            self.info_camera_make.setText("-")
            self.info_camera_model.setText("-")
            self.info_lens_make.setText("-")
            self.info_lens_model.setText("-")
            self.info_film.setText("-")
            self.info_location.setText("-")
            for _, value in self.extra_details.values():
                value.setText("-")
            self.info_date.setText("-")
            self.info_status.setText("-")
            self.info_aperture.setText("-")
            self.info_shutter.setText("-")
            self.info_iso.setText("-")
            self.info_focal_native.setText("-")
            self.info_focal_35mm.setText("-")
            self.thumb_label.setText(tr("Select a photo to preview"))
            return
        row = selection[0].row()
        photo = self.model.photos[row]
        exif = photo.exif_data or {}
        self.info_file.setText(str(photo.file_name))
        self.info_camera_make.setText(str(exif.get("Make", "--")) if photo.exif_data else "--")
        self.info_camera_model.setText(str(exif.get("Model", "--")) if photo.exif_data else "--")
        self.info_lens_make.setText(str(exif.get("LensMake", "--")) if photo.exif_data else "--")
        self.info_lens_model.setText(str(exif.get("LensModel", "--")) if photo.exif_data else "--")
        self.info_film.setText(str(photo.film_stock or exif.get("Film", "--")))
        def format_focal(val):
            if not val or val == "--": return "--"
            val = str(val).replace('.0 mm', ' mm')
            if val.replace('mm', '').strip().isdigit() and 'mm' not in val.lower():
                val = f"{val.strip()} mm"
            return val

        self.info_focal_native.setText(format_focal(photo.focal_length or exif.get("FocalLength", "--")))
        self.info_focal_35mm.setText(format_focal(photo.focal_length_35mm or exif.get("FocalLengthIn35mmFormat", "--")))
        
        self.info_location.setText(photo.location or "--")
        for key, value in (
            ("RollName", exif.get("TapeName")), ("FrameNumber", exif.get("ImageNumber")),
            ("Coordinates", photo.gps), ("GPSAltitude", photo.gps_altitude), ("Notes", exif.get("UserComment")),
        ):
            self.extra_details[key][1].setText("--" if value is None else str(value))
        raw_date = exif.get("DateTimeOriginal", "--") if photo.exif_data else "--"
        self.info_date.setText(self._format_date_for_ui(raw_date))
        
        status_display = tr(photo.status) + (tr(" (Modified)") if photo.is_modified else "")
        self.info_status.setText(status_display)
        
        # Exposure data / 曝光数据
        self.info_aperture.setText(f"{photo.aperture}" if photo.aperture else "--")
        
        # Shutter formatting: >= 1s adds 'S', fractions have no suffix
        # 快门格式：1s 及以上带 S，分数不带后缀
        shutter_display = "--"
        if photo.shutter_speed:
            if "/" in photo.shutter_speed:
                shutter_display = photo.shutter_speed
            else:
                try:
                    clean_sh = photo.shutter_speed.replace('S', '').replace('s', '').strip()
                    s_val = float(clean_sh)
                    shutter_display = f"{s_val}S" if s_val >= 1.0 else f"{s_val}"
                except (TypeError, ValueError):
                    shutter_display = photo.shutter_speed
        self.info_shutter.setText(shutter_display)
        self.info_iso.setText(photo.iso or "--")
        
        self._ensure_thumbnail(photo)

    def _ensure_thumbnail(self, photo):
        """Load and cache a thumbnail for inspector / 为检查器加载并缓存缩略图"""
        if photo.thumbnail is not None:
            if photo.file_path in self._previews:
                self._previews.move_to_end(photo.file_path)
            self._update_display_pixmap(photo, photo.thumbnail)
            return

        # Prevent duplicate loads for the same path
        # 防止同一路径的重复加载
        if photo.file_path in self._loading_thumbnails:
            return

        # Load asynchronously to avoid blocking UI / 异步加载保持 UI 响应
        self.thumb_label.setText(tr("Loading preview..."))
        self._loading_thumbnails[photo.file_path] = photo
        
        # Studio-grade ultra-res target (1024px is enough for Retina sidebar)
        worker = ThumbnailWorker(photo.file_path, QSize(1024, 1024))
        
        # Explicitly connect to methods to ensure QueuedConnection (Main Thread execution)
        # 显式连接到方法以确保使用队列连接（在主线程执行）
        worker.signals.finished.connect(self._on_thumbnail_ready)
        worker.signals.error.connect(self._on_thumbnail_error_handler)
        submit_preview(self.threadpool, worker)

    def _on_thumbnail_ready(self, file_path, image):
        """Finalize thumbnail in GUI thread / 在 GUI 线程完成缩略图"""
        photo = self._loading_thumbnails.pop(file_path, None)
        if photo is not self.model.lookup(file_path):
            self._refresh_inspector()
            return
        if photo:
            pixmap = QPixmap.fromImage(image)
            self._on_thumbnail_loaded(photo, file_path, pixmap)

    def _on_thumbnail_error_handler(self, file_path, error_msg):
        """Handle error in GUI thread / 在 GUI 线程处理错误"""
        photo = self._loading_thumbnails.pop(file_path, None)
        if photo is not self.model.lookup(file_path):
            self._refresh_inspector()
            return
        if photo:
            self._on_thumbnail_error(photo, file_path, error_msg)

    def _on_thumbnail_loaded(self, photo, file_path, pixmap):
        """Callback when thumbnail is ready / 缩略图就绪时的回调"""
        # Ensure we're still looking at the same file
        # 确保我们仍在查看同一文件
        photo.thumbnail = pixmap
        self._previews[photo.file_path] = photo
        for old in trim_cache(self._previews, get_config().get("max_cache_size", 100), lambda p: p.thumbnail):
            old.thumbnail = None
        selected = self.table_view.selectedIndexes()
        if selected:
            current_photo = self.model.photos[selected[0].row()]
            if current_photo.file_path == file_path:
                self._update_display_pixmap(photo, pixmap)

    def _on_thumbnail_error(self, photo, file_path, error_msg):
        """Callback when loading failed / 加载失败时的回调"""
        logger.error(f"Async thumbnail error for {file_path}: {error_msg}")
        selected = self.table_view.selectedIndexes()
        if selected:
            current_photo = self.model.photos[selected[0].row()]
            if current_photo.file_path == file_path:
                self.thumb_label.setText(tr("No preview"))

    def _update_display_pixmap(self, photo, pixmap):
        """Unified method to scale and rotate pixmap for UI / 统一的 UI 缩放与旋转方法"""
        if pixmap is None or pixmap.isNull():
            self.thumb_label.setText(tr("No preview"))
            return

        # 1. Apply Rotation / 应用旋转
        if photo.rotation != 0:
            transform = QTransform().rotate(photo.rotation)
            pixmap = pixmap.transformed(transform, Qt.TransformationMode.SmoothTransformation)
        
        # 2. High-DPI aware scaling within sidebar constraints
        # 在侧边栏限制内进行高 DPI 缩放
        dpr = self.devicePixelRatioF()
        # Max available space in the label
        max_w, max_h = self.thumb_label.width() - 8, self.thumb_label.height() - 8
        
        # Scale to match physical pixels for "Retina" clarity
        display_pix = pixmap.scaled(int(max_w * dpr), int(max_h * dpr), 
                                  Qt.AspectRatioMode.KeepAspectRatio, 
                                  Qt.TransformationMode.SmoothTransformation)
        # Tell Qt to treat this as a 'dpr' resolution image
        display_pix.setDevicePixelRatio(dpr)
        
        # Set to label - label's fixed size + AlignCenter will handle the rest
        self.thumb_label.setPixmap(display_pix)

    def rotate_photo(self, angle: int):
        """Rotate the currently selected photo / 旋转当前选中的照片"""
        selection = self.table_view.selectionModel().selectedRows()
        if not selection:
            return
        
        row = selection[0].row()
        photo = self.model.photos[row]
        
        # Update rotation state (0, 90, 180, 270)
        photo.rotation = (photo.rotation + angle) % 360
        
        # Refresh inspector to show new orientation
        self._refresh_inspector()
        logger.info(f"Rotated photo {photo.file_name} to {photo.rotation} degrees")

    def _stop_worker(self):
        """Gracefully stop worker thread / 优雅停止工作线程"""
        if hasattr(self, "worker_thread") and self.worker_thread.isRunning():
            self.worker_thread.quit()
            self.worker_thread.wait()
        self.worker.close()

    def _finish_close(self):
        """所有操作完成后退出 / Drain accepted operations before teardown."""
        if self._closing and not (self._jobs or self._pending_single or self._read_queue):
            QTimer.singleShot(0, self.close)

    def closeEvent(self, event):
        if not self._closing and self.isVisible() and get_config().get("confirm_on_exit", True):
            if QMessageBox.question(self, "DataPrism", tr("Quit DataPrism?")) != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        if not self._closing:
            self._save_now()
        self._closing = True
        if self._jobs or self._pending_single or self._read_queue:
            self.setEnabled(False)
            event.ignore()
            return
        self._stop_worker()
        event.accept()
    
    def toggle_language(self):
        """Toggle UI language between Chinese and English / 在中英文之间切换界面语言"""
        new_lang = toggle_language()
        sync_qt_language()
        config = get_config()
        config.set("language", "zh_CN" if new_lang == "zh" else "en", False)
        if not config.save():
            QMessageBox.warning(self, tr("Settings"), tr("Could not save language preference"))
        self.refresh_ui()
        # Header refresh
        self.model.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, self.model.columnCount() - 1)
        self.table_view.horizontalHeader().viewport().update()
        
        # Update language button text / 更新语言按钮文本
        self.lang_btn.setText("中" if new_lang == "en" else "EN")
    
    def refresh_ui(self):
        """Refresh all UI text with current language / 用当前语言刷新所有 UI 文本"""
        # Update sidebar / 更新侧边栏
        self.sidebar_title.setText(tr("Quick Write"))
        self.json_import_btn.setText(tr("Import Metadata"))
        self.template_btn.setText(tr("Get Import Template"))
        self.template_btn.setToolTip(tr("Fill in the template, then open it with Import Metadata."))
        self.excel_template_action.setText(tr("Excel Template (.xlsx)"))
        self.json_template_action.setText(tr("JSON Template (.json)"))
        self.refresh_btn.setText(tr("Refresh EXIF"))
        
        self.quick_camera_make.setPlaceholderText(tr("Camera Make"))
        self.quick_camera_model.editor().setPlaceholderText(tr("Camera Model"))
        self.quick_lens_make.setPlaceholderText(tr("Lens Make"))
        self.quick_lens_model.editor().setPlaceholderText(tr("Lens Model"))
        self.quick_focal.setPlaceholderText(tr("Focal Length"))
        self.quick_focal_35mm.setPlaceholderText(tr("Focal Length (35mm)"))
        self.quick_film.editor().setPlaceholderText(tr("Film Stock"))
        self.quick_apply_btn.setText(tr("Apply to All"))
        self.quick_apply_selected_btn.setText(tr("Apply to Selected"))
        
        # Update content area / 更新内容区域
        self.browse_btn.setText(tr("Add Photos"))
        self.placeholder.setAccessibleName(self.browse_btn.text())
        self.empty_title.setText(tr("Add photos to begin"))
        self.activity_toggle.setToolTip(tr("Show activity") if self.log_console.isHidden() else tr("Hide activity"))
        self.table_view.setAccessibleDescription(tr("Double-click a cell to edit"))
        self.console_title.setText(tr("Process Status"))
        self.log_console.setPlainText("\n".join(map(self._activity_text, self._activity)))
        self.log_console.moveCursor(self.log_console.textCursor().MoveOperation.End)
        
        # Tooltips / 工具提示
        self.settings_btn.setToolTip(tr("Settings"))
        self.about_btn.setToolTip(tr("About"))
        self.rotate_ccw_btn.setToolTip(tr("Rotate Left"))
        self.rotate_cw_btn.setToolTip(tr("Rotate Right"))
        self.lang_btn.setToolTip(tr("Switch to Chinese") if get_current_language() == 'en' else tr("Switch to English"))
        
        for button in (self.settings_btn, self.about_btn, self.lang_btn, self.rotate_cw_btn, self.rotate_ccw_btn):
            button.setAccessibleName(button.toolTip())

        # Update inspector / 更新检查器
        self.inspector_title.setText(tr("Inspector"))
        self.basic_label.setText(tr("Basic Info"))
        self.file_label.setText(tr("File:"))
        self.camera_make_label.setText(tr("Camera Make:"))
        self.camera_model_label.setText(tr("Camera Model:"))
        self.lens_make_label.setText(tr("Lens Make:"))
        self.lens_model_label.setText(tr("Lens Model:"))
        self.film_label.setText(tr("Film Stock:"))
        self.location_label.setText(tr("Location:"))
        for key, (label, _) in self.extra_details.items():
            label.setText(tr(key))
        self.date_label.setText(tr("Date:"))
        self.status_label.setText(tr("Status:"))
        self.focal_native_label.setText(tr("Focal Length:"))
        self.focal_35mm_label.setText(tr("Focal Length (35mm):"))
        
        # Update LCD labels
        self.ap_title_label.setText(tr("Aperture"))
        self.sh_title_label.setText(tr("Shutter"))
        self.iso_title_label.setText(tr("ISO"))
        
        self.exposure_label.setText(tr("Digital Back Display"))
        
        # Re-initialize layout state based on new language text sizes
        # 根据新语言文本大小重新初始化布局状态
        self._update_layout_factors()
        
        # Refresh current selection display
        # 刷新当前选中项显示
        self._refresh_inspector()
    
    def save_metadata_template(self, extension="json"):
        """Copy the selected template atomically, preserving Excel formatting."""
        name = f"DataPrism-template.{extension}"
        kind = "Excel" if extension == "xlsx" else "JSON"
        path, _ = QFileDialog.getSaveFileName(self, tr("Get Import Template"), name, f"{kind} (*.{extension})")
        if not path:
            return
        if Path(path).suffix.lower() != "." + extension:
            QMessageBox.warning(self, tr("Get Import Template"), tr("Expected .{ext} filename", ext=extension))
            return
        try:
            data = Path(get_resource_path("src/resources/" + name)).read_bytes()
            target = QSaveFile(path)
            if not target.open(QIODevice.OpenModeFlag.WriteOnly) or target.write(data) != len(data) or not target.commit():
                raise OSError(target.errorString())
            self.add_log("Template saved", path=path)
        except OSError as exc:
            QMessageBox.warning(self, tr("Get Import Template"), tr("Save failed: {error}", error=exc))

    def import_metadata(self):
        """Import metadata from JSON/CSV/TXT and show editor dialog / 从 JSON/CSV/TXT 导入元数据并显示编辑对话框"""
        # Check if photos are imported / 检查是否已导入照片
        if self.model.rowCount() == 0:
            QMessageBox.warning(
                self, 
                tr("No photos imported"), 
                tr("Please import photos first")
            )
            return
        
        # Select metadata file / 选择元数据文件
        from src.core.config import get_config
        cfg = get_config()
        last_path = cfg.get('last_import_path', '')
        
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            tr("Select metadata file"),
            last_path,
            tr("Metadata Files (*.json *.jsonl *.ndjson *.xlsx *.csv *.tsv *.txt)")
        )
        
        if not file_path:
            return
            
        # Update last path memory / 更新路径记忆
        cfg.set('last_import_path', str(Path(file_path).parent))
        
        try:
            # Check file type and parse accordingly
            # 根据文件类型选择解析方式
            if file_path.lower().endswith(('.xlsx', '.csv', '.tsv', '.txt')):
                from src.core.csv_parser import CSVParser
                
                # Parse CSV file
                csv_parser = CSVParser(file_path)
                headers, rows = csv_parser.parse()
                if csv_parser.issues:
                    raise ValueError(tr("Unexpected field count: {rows}", rows=csv_parser.issues[:10]))
                
                if not headers or not rows:
                    QMessageBox.warning(self, tr("Import Metadata"), tr("No data found in file"))
                    return
                
                # Direct to Unified Editor
                editor = MetadataEditorDialog(self.model.photos, [], headers, rows, self)
                editor.requests_write.connect(self.execute_metadata_write_tasks)
                editor.exec()
                editor.deleteLater()
                return 
            
            else:
                # JSON import (existing logic)
                # JSON 导入（现有逻辑）
                progress = QProgressDialog(
                    tr("Parsing metadata..."),
                    "",
                    0, 
                    0, 
                    self
                )
                progress.setCancelButton(None)
                progress.setWindowModality(Qt.WindowModality.WindowModal)
                progress.show()
                
                parser = MetadataParser()
                try:
                    metadata_entries = parser.parse_file(file_path)
                finally:
                    progress.close()
                
                if not metadata_entries:
                    progress.close()
                    QMessageBox.warning(self, tr("Import Metadata"), tr("No valid entries found in file"))
                    return
                
                progress.close()
            
            # Show editor dialog / 显示编辑对话框
            editor = MetadataEditorDialog(self.model.photos, metadata_entries, parent=self)
            editor.requests_write.connect(self.execute_metadata_write_tasks)
            editor.exec()
            editor.deleteLater()
                
        except Exception as e:
            logger.exception("Metadata import failed")
            if isinstance(e, json.JSONDecodeError):
                detail = tr("Invalid JSON at line {line}, column {col}", line=e.lineno, col=e.colno)
            elif isinstance(e, ValueError) and not isinstance(e, UnicodeError):
                detail = str(e)
            else:
                detail = tr("See the log for details.")
            QMessageBox.critical(self, tr("Import Metadata"), tr("Error importing metadata: {msg}", msg=detail))
            self.add_log("Import failed")

    def execute_metadata_write_tasks(self, tasks: list, draft=None):
        """按批次保存草稿 / Keep draft ownership per job."""
        if not tasks or self._closing:
            return
        if not self.worker_thread.isRunning():
            self.worker_thread.start()
        self._flush_edits()
        for task in tasks:
            photo = self.model.lookup(task["file_path"])
            if photo:
                photo.saving += 1
                photo.status = "saving"
        self._refresh_inspector()
        job = uuid4().hex
        self._jobs[job] = draft
        self.add_log("Initiating batch metadata write...")
        request: list[dict] = [dict(task, job_id=job) for task in tasks]
        request[0]["options"] = self.worker.options()
        self.start_batch_write.emit(request)

    def _on_batch_write_complete(self, result):
        if not result.get("batch_write"):
            return
        job = result.get("job_id")
        if job and job not in self._jobs:
            return
        draft = self._jobs.pop(job, None)
        self._apply_results(result.get("results", []))
        failed = result.get("failed", 0)
        if not failed and draft and draft == self._quick_draft():
            for widget in self._quick_fields():
                if isinstance(widget, QComboBox):
                    widget.setEditText("")
                else:
                    widget.clear()
        msg = tr("Successfully wrote metadata to {count} file(s)").format(count=result.get("success", 0))
        if failed:
            msg += "\n" + tr("Failed or unverified: {count}", count=failed)
        self.add_log("Successfully wrote metadata to {count} file(s)", count=result.get("success", 0))
        if failed:
            self.add_log("Failed or unverified: {count}", count=failed)
        if not self._closing and (failed or get_config().get("show_completion_dialog", True)):
            QMessageBox.information(self, tr("Write Metadata"), msg)
        self._finish_close()

    def _init_quick_write_history(self):
        """Initialize combobox history from Config / 从配置初始化组合框历史"""
        config = get_config()
        if not config.history:

            return
            
        # Block signals to prevent auto-fill during init
        self.quick_camera_model.blockSignals(True)
        self.quick_lens_model.blockSignals(True)
        
        # Camera Models
        cameras = config.history.get_cameras()

        self.quick_camera_model.clear()
        self.quick_camera_model.addItems(sorted(cameras.keys()))
        self.quick_camera_model.editor().clear()
        
        # Lens Models
        lenses = config.history.get_lenses()

        self.quick_lens_model.clear()
        self.quick_lens_model.addItems(sorted(lenses.keys()))
        self.quick_lens_model.editor().clear()
        
        # Film Stocks
        films = config.history.get_films()

        self.quick_film.clear()
        self.quick_film.addItems(films)
        self.quick_film.editor().clear()
        
        self.quick_camera_model.blockSignals(False)
        self.quick_lens_model.blockSignals(False)
        
        # Setup context menu for removing items / 设置上下文菜单以删除项目
        for combo in [self.quick_camera_model, self.quick_lens_model, self.quick_film]:
            # Must attach to the view() (the popup list) to get right-clicks on items
            view = combo.view()
            view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            view.customContextMenuRequested.connect(lambda pos, c=combo: self._on_history_context_menu(pos, c))
        
    def _on_camera_model_changed(self, text):
        """Auto-fill camera make when model changes / 当型号改变时自动填充品牌"""
        config = get_config()
        if not config.history: return
        
        make = config.history.get_cameras().get(text)
        if make:
            self.quick_camera_make.setText(make)
            
    def _on_lens_model_changed(self, text):
        """Auto-fill lens make when model changes / 当镜头型号改变时自动填充品牌"""
        config = get_config()
        if not config.history: return
        
        make = config.history.get_lenses().get(text)
        if make:
            self.quick_lens_make.setText(make)
            
    def _on_history_context_menu(self, pos, combo):
        """Show context menu to delete history item / 显示上下文菜单以删除历史项目"""
        view = combo.view()
        # Ensure we clicked on an item / 确保点击了项目
        index = view.indexAt(pos)
        if not index.isValid():
            return
            
        text = combo.itemText(index.row())
        if not text:
            return
            
        # Parent menu to the view to try and keep context / 将菜单父级设置为视图以保持上下文
        menu = StyleManager.create_menu(view)
        delete_action = menu.addAction(tr("Remove '{text}'").format(text=text))
        
        # Prevent popup from closing / 防止弹出窗口关闭
        if hasattr(combo, 'set_skip_hide'):
            combo.set_skip_hide(True)
            
        try:
            action = menu.exec(view.mapToGlobal(pos))
        finally:
            if hasattr(combo, 'set_skip_hide'):
                combo.set_skip_hide(False)
        
        if action == delete_action:
            # Confirm deletion / 确认删除
            reply = QMessageBox.question(
                self, 
                tr("Confirm Deletion"), 
                tr("Are you sure you want to remove '{text}' from history?").format(text=text),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            
            if reply == QMessageBox.StandardButton.Yes:
                # Remove from UI first
                combo.removeItem(index.row())
                # Clear text if it matches deleted item
                if combo.currentText() == text:
                    combo.setEditText("")
                
                # Remove from config / 从配置中移除
                config = get_config()
                if not config.history: return
                
                if combo == self.quick_camera_model:
                     config.history.remove_camera(text)
                elif combo == self.quick_lens_model:
                    config.history.remove_lens(text)
                elif combo == self.quick_film:
                    config.history.remove_film(text)
                    
                # If deleted item was currently selected, clear related fields
                # 如果删除的项目当前被选中，清除相关字段
                if combo == self.quick_camera_model:
                    self.quick_camera_make.clear()
                elif combo == self.quick_lens_model:
                    self.quick_lens_make.clear()
                    
                # Re-show popup to allow continuous editing/viewing
                # 重新显示弹出窗口以允许连续编辑/查看
                # With HistoryComboBox, the popup might still be open, but we ensure it here
                combo.showPopup()

    def _quick_fields(self):
        return (self.quick_camera_make, self.quick_camera_model, self.quick_lens_make,
                self.quick_lens_model, self.quick_focal, self.quick_focal_35mm, self.quick_film)

    def _quick_draft(self):
        return tuple((w.currentText() if isinstance(w, QComboBox) else w.text()).strip()
                     for w in self._quick_fields())

    def on_quick_apply(self):
        self._quick_write(self.model.photos, True)

    def on_quick_apply_selected(self):
        rows = self.table_view.selectionModel().selectedRows()
        if not rows:
            QMessageBox.warning(self, tr("No photos selected"), tr("Please select photos first"))
            return
        self._quick_write([self.model.photos[i.row()] for i in rows], False)

    def _quick_write(self, photos, confirm):
        """共用快速写入校验 / Validate before submitting either quick action."""
        draft = self._quick_draft()
        if not photos or not any(draft):
            return
        keys = ("Make", "Model", "LensMake", "LensModel", "FocalLength", "FocalLengthIn35mmFormat", "Film")
        data: dict[str, str] = dict(zip(keys, draft))
        try:
            fields = self.model._apply_metadata_internal(photos[0], data)
        except ValueError as exc:
            QMessageBox.warning(self, tr("Quick Write"), str(exc))
            return
        if confirm and QMessageBox.question(self, tr("Quick Write"),
                tr("Batch update {count} files?").format(count=len(photos))) != QMessageBox.StandardButton.Yes:
            return
        history = get_config().history
        history.add_camera(data["Model"], data["Make"])
        history.add_lens(data["LensModel"], data["LensMake"])
        history.add_film(data["Film"])
        self.execute_metadata_write_tasks([dict(file_path=p.file_path, exif_data=fields) for p in photos], draft)

    def show_context_menu(self, pos):
        """Show context menu for table view / 显示表格右键菜单"""
        if not self.table_view.selectionModel().hasSelection():
            return
            
        from PySide6.QtGui import QAction
        
        menu = StyleManager.create_menu(self)
        remove_action = QAction(tr("Remove"), self)
        remove_action.triggered.connect(self.remove_selected_photos)
        menu.addAction(remove_action)
        
        menu.exec_(self.table_view.viewport().mapToGlobal(pos))
        
    def remove_selected_photos(self):
        """Remove selected photos from the list / 从列表中移除选中的照片"""
        selection = self.table_view.selectionModel().selectedRows()
        if not selection:
            return
            
        reply = QMessageBox.question(
            self,
            tr("Remove"),
            tr("Remove selected photos?"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            # Sort rows in reverse order to avoid index issues during removal
            rows = sorted([index.row() for index in selection], reverse=True)
            for row in rows:
                self._previews.pop(self.model.photos[row].file_path, None)
                self.model.removeRow(row)
            
            # Update placeholder visibility
            self._update_layout_factors()
            
            self.add_log("Removed selected photos.")
    
    def _activity_text(self, entry):
        timestamp, key, values, path, details = entry
        message = tr(key, **values)
        if path:
            message += f" · {path}"
        if details:
            message += " · " + tr("Details in log")
        return f"{timestamp}   {message}"

    def add_log(self, message: str, *, path=None, details=False, **values):
        from datetime import datetime

        entry = (datetime.now().strftime("%H:%M:%S"), message, values, path, details)
        self._activity.append(entry)
        if details and self.log_console.isHidden():
            self._toggle_activity()
        self.log_console.appendPlainText(self._activity_text(entry))

    def refresh_exif(self):
        """Refresh EXIF data for all photos / 刷新所有照片的 EXIF 数据"""
        if not self.model.photos:
            QMessageBox.information(self, tr("Refresh EXIF"), tr("No photos to refresh"))
            return
        
        # Re-read EXIF for all photos with progress dialog / 重新读取所有照片的 EXIF 并显示进度
        file_paths = [photo.file_path for photo in self.model.photos]
        self.queue_exif_read(file_paths, show_progress=True)

    def _format_date_for_ui(self, val):
        """Standardize date string for UI display / 为 UI 显示标准化日期字符串"""
        if not val or val == "--": return "--"
        # Clean technical ISO markers
        s = str(val).replace('T', ' ').replace('Z', '').split('+')[0].strip()
        if ' ' in s:
            parts = s.split(' ')
            d_p = parts[0]
            t_p = parts[1] if len(parts) > 1 else "00:00:00"
            return f"{d_p.replace(':', '-').replace('/', '-')} {t_p.replace('-', ':')}"
        return s.replace(':', '-').replace('/', '-')
    def _on_header_context_menu(self, pos):
        """Show context menu to toggle column visibility / 显示右键菜单切换列可见性"""
        menu = StyleManager.create_menu(self)
        
        for i, col_name in enumerate(PhotoDataModel.COLUMNS):
            # Special case for "File" (index 0) - usually always visible
            # "File" 列（索引 0）通常始终显示
            action = menu.addAction(tr(col_name))
            action.setCheckable(True)
            action.setChecked(not self.table_view.isColumnHidden(i))
            
            # Disable unchecking the "File" column to ensure at least one column is visible
            if i == 0:
                action.setEnabled(False)
                
            # Use data attribute to pass column index
            action.setData(i)
            action.triggered.connect(lambda checked, idx=i: self._toggle_column_visibility(idx, checked))
            
        menu.exec(self.table_view.horizontalHeader().mapToGlobal(pos))

    def _toggle_column_visibility(self, col_idx, visible):
        """Show/hide column and save to config / 显示/隐藏列并保存到配置"""
        self.table_view.setColumnHidden(col_idx, not visible)
        
        # Update and save config
        visible_list = []
        for i in range(self.model.columnCount()):
            if not self.table_view.isColumnHidden(i):
                visible_list.append(PhotoDataModel.COLUMNS[i])
        
        get_config().set("visible_columns", visible_list)
        logger.debug(f"Column visibility updated in config: {visible_list}")

    def _apply_column_visibility(self):
        """Load and apply visibility from config / 从配置加载并应用可见性"""
        visible_cols = get_config().get("visible_columns", None)
        if visible_cols is None:
            return
            
        for i, col_name in enumerate(PhotoDataModel.COLUMNS):
            if col_name not in visible_cols and i != 0: # File (0) is always shown
                self.table_view.setColumnHidden(i, True)
            else:
                self.table_view.setColumnHidden(i, False)
