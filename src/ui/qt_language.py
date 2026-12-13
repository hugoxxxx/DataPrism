"""Keep standard Qt dialogs and edit menus in the application language."""

import logging

from PySide6.QtCore import QCoreApplication, QLibraryInfo, QTranslator

from src.utils.i18n import get_current_language


def sync_qt_language():
    app = QCoreApplication.instance()
    if app is None:
        return
    name = "DataPrismQtChinese"
    translator = app.findChild(QTranslator, name)
    if get_current_language() == "zh":
        if translator is not None:
            return
        translator = QTranslator(app)
        if translator.load("qtbase_zh_CN", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
            translator.setObjectName(name)
            app.installTranslator(translator)
        else:
            logging.getLogger(__name__).warning("Qt Simplified Chinese translations unavailable")
            translator.deleteLater()
    elif translator is not None:
        app.removeTranslator(translator)
        translator.setObjectName("")
        translator.deleteLater()
