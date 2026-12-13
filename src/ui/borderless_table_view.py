from PySide6.QtCore import Qt
from PySide6.QtWidgets import QTableView


class BorderlessTableView(QTableView):
    """
    Use native viewport painting with a borderless cell delegate.
    """
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        # Disable all grid-related features
        self.setShowGrid(False)
        self.setGridStyle(Qt.PenStyle.NoPen)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        
        # Disable frame
        self.setFrameShape(QTableView.Shape.NoFrame)
        self.setFrameShadow(QTableView.Shadow.Plain)
        self.setLineWidth(0)
        self.setMidLineWidth(0)
        
        # Set selection behavior
        self.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.setAlternatingRowColors(True)
        
        # Disable vertical header
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(40)
