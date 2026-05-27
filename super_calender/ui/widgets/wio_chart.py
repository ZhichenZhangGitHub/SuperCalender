"""WIO monthly trend chart using pyqtgraph."""

from __future__ import annotations

import pyqtgraph as pg
from PySide6.QtWidgets import QWidget, QVBoxLayout, QSizePolicy
from PySide6.QtGui import QColor

from super_calender.services.wio_engine import get_monthly_trends
from super_calender.utils.i18n import I18n


class WioChart(QWidget):
    """Bar chart showing monthly WIO rates with a compliance threshold line."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(165)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # White background
        pg.setConfigOption("background", "#FFFFFF")
        pg.setConfigOption("foreground", "#212529")

        self._plot = pg.PlotWidget()
        self._plot.setLabel("left", I18n.t("wio.rate_label"), units="%")
        self._plot.setLabel("bottom", I18n.t("wio.month_label"))
        self._plot.showGrid(x=True, y=True, alpha=0.3)
        self._plot.setMouseEnabled(x=False, y=False)
        self._plot.setMenuEnabled(False)
        self._plot.hideButtons()
        self._plot.setXRange(0.5, 12.5, padding=0)
        self._plot.setYRange(0, 100, padding=0)
        self._plot.setLimits(xMin=0.5, xMax=12.5, yMin=0, yMax=100)

        self._threshold_line = pg.InfiniteLine(
            pos=55, angle=0, pen=pg.mkPen(color="#DC3545", width=2, style=pg.QtCore.Qt.PenStyle.DashLine)
        )
        self._plot.addItem(self._threshold_line)

        self._bar_item: pg.BarGraphItem | None = None

        layout.addWidget(self._plot)

    def update_data(self, year: int) -> None:
        trends = get_monthly_trends(year)

        x = list(range(1, 13))
        heights = [r.rate for r in trends]
        colors = []
        for r in trends:
            if r.status == "green":
                colors.append(QColor("#28A745"))
            elif r.status == "yellow":
                colors.append(QColor("#FFC107"))
            else:
                colors.append(QColor("#DC3545"))

        # Threshold
        if trends:
            self._threshold_line.setPos(trends[0].target_rate)

        # Clear old bars
        if self._bar_item is not None:
            self._plot.removeItem(self._bar_item)

        self._bar_item = pg.BarGraphItem(
            x=x, height=heights, width=0.6, brushes=colors
        )
        self._plot.addItem(self._bar_item)
        self._plot.setXRange(0.5, 12.5, padding=0)
        self._plot.setYRange(0, 100, padding=0)

        # X axis ticks
        if I18n._lang == "zh_CN":
            ticks = [(i, f"{i}月") for i in range(1, 13)]
        else:
            from calendar import month_abbr
            ticks = [(i, month_abbr[i]) for i in range(1, 13)]
        self._plot.getAxis("bottom").setTicks([ticks])

    def refresh_labels(self) -> None:
        self._plot.setLabel("left", I18n.t("wio.rate_label"), units="%")
        self._plot.setLabel("bottom", I18n.t("wio.month_label"))

        if I18n._lang == "zh_CN":
            ticks = [(i, f"{i}月") for i in range(1, 13)]
        else:
            from calendar import month_abbr
            ticks = [(i, month_abbr[i]) for i in range(1, 13)]
        self._plot.getAxis("bottom").setTicks([ticks])
