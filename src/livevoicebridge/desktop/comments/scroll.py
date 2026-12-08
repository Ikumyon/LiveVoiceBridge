from PySide6.QtCore import QEvent, QModelIndex, QObject, QPersistentModelIndex, QPoint, Qt, QTimer
from PySide6.QtGui import QKeyEvent, QWheelEvent
from PySide6.QtWidgets import QAbstractItemView, QListView, QToolButton

_SCROLL_KEYS = {
    Qt.Key.Key_Up,
    Qt.Key.Key_Down,
    Qt.Key.Key_Left,
    Qt.Key.Key_Right,
    Qt.Key.Key_PageUp,
    Qt.Key.Key_PageDown,
    Qt.Key.Key_Home,
    Qt.Key.Key_End,
}


class CommentScroll(QObject):
    def __init__(self, view: QListView, latest_button: QToolButton) -> None:
        super().__init__(view)
        self._view = view
        self._bar = view.verticalScrollBar()
        self._latest_button = latest_button
        self._following = True
        self._wheel_active = False
        self._user_input_pending = False
        self._anchor: tuple[QPersistentModelIndex, int] | None = None
        self._update_timer = QTimer(self)
        self._update_timer.setSingleShot(True)
        self._update_timer.timeout.connect(self._update_scroll)
        self._bar.rangeChanged.connect(self.refresh)
        self._bar.actionTriggered.connect(self._begin_user_scroll)
        self._bar.sliderPressed.connect(self._begin_user_scroll)
        self._bar.sliderReleased.connect(self._begin_user_scroll)
        self._latest_button.clicked.connect(self.jump_to_latest)
        for widget in (view, view.viewport(), self._bar):
            widget.installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802
        if isinstance(event, QWheelEvent):
            phase = event.phase()
            if phase != Qt.ScrollPhase.NoScrollPhase or event.pixelDelta().y() or event.angleDelta().y():
                self._wheel_active = phase not in {Qt.ScrollPhase.NoScrollPhase, Qt.ScrollPhase.ScrollEnd}
                self._begin_user_scroll()
        elif isinstance(event, QKeyEvent) and event.type() == QEvent.Type.KeyPress and event.key() in _SCROLL_KEYS:
            self._begin_user_scroll()
        elif watched is self._view and event.type() == QEvent.Type.Hide:
            self._wheel_active = False
        return False

    def refresh(self) -> None:
        if not self._update_timer.isActive():
            self._update_timer.start(0)

    def jump_to_latest(self) -> None:
        self._anchor = None
        self._user_input_pending = False
        self._following = True
        self.refresh()

    def before_rows_change(self, removed: int) -> None:
        self._settle_user_scroll()
        if removed <= 0 or self._following or self._wheel_active or self._bar.isSliderDown():
            return
        index = self._view.indexAt(QPoint(1, 0))
        if index.isValid() and index.row() >= removed:
            self._anchor = QPersistentModelIndex(index), self._view.visualRect(index).top()

    def _begin_user_scroll(self) -> None:
        self._anchor = None
        self._user_input_pending = True
        self.refresh()

    def _settle_user_scroll(self) -> None:
        if self._user_input_pending:
            self._user_input_pending = False
            self._following = self._bar.value() == self._bar.maximum()

    def _update_scroll(self) -> None:
        self._settle_user_scroll()
        if not self._wheel_active and not self._bar.isSliderDown():
            if self._following:
                self._view.scrollToBottom()
            elif self._anchor is not None:
                self._restore_anchor()
        self._latest_button.setVisible(not self._following and self._bar.maximum() > self._bar.minimum())

    def _restore_anchor(self) -> None:
        assert self._anchor is not None
        index, top = self._anchor
        self._anchor = None
        if index.isValid():
            self._view.scrollTo(QModelIndex(index), QAbstractItemView.ScrollHint.PositionAtTop)
            offset = self._view.visualRect(index).top() - top
            self._bar.setValue(self._bar.value() + offset)
