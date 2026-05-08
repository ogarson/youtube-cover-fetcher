"""YouTube Cover Fetcher — PyQt6 desktop application."""

import sys
from io import BytesIO

from PyQt6.QtCore import QThread, pyqtSignal, Qt
from PyQt6.QtGui import QPixmap, QImage, QClipboard
from PyQt6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QLabel,
    QFileDialog,
    QStatusBar,
    QMainWindow,
    QFrame,
    QMessageBox,
    QSizePolicy,
)

from thumbnail_fetcher import extract_video_id, fetch_thumbnail, fetch_video_title


class FetchThread(QThread):
    """Worker thread to fetch thumbnail without blocking the UI."""
    finished = pyqtSignal(object)  # ThumbnailResult | None
    error = pyqtSignal(str)

    def __init__(self, video_id: str):
        super().__init__()
        self.video_id = video_id

    def run(self):
        try:
            result = fetch_thumbnail(self.video_id)
            if result:
                result.title = fetch_video_title(self.video_id)
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self._result = None
        self._fetch_thread = None
        self._init_ui()

    def _init_ui(self):
        self.setWindowTitle("YouTube 封面获取工具")
        self.setMinimumSize(680, 560)
        self.setStyleSheet(self._stylesheet())

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setSpacing(12)
        layout.setContentsMargins(24, 20, 24, 16)

        # --- Title ---
        title = QLabel("YouTube 封面获取工具")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setObjectName("appTitle")
        layout.addWidget(title)

        # --- Input row ---
        input_row = QHBoxLayout()
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("粘贴 YouTube 视频链接到这里...")
        self.url_input.setClearButtonEnabled(True)
        self.url_input.returnPressed.connect(self._on_fetch)
        input_row.addWidget(self.url_input)

        self.fetch_btn = QPushButton("获取封面")
        self.fetch_btn.setObjectName("fetchBtn")
        self.fetch_btn.clicked.connect(self._on_fetch)
        input_row.addWidget(self.fetch_btn)
        layout.addLayout(input_row)

        # --- Preview area ---
        self.preview_frame = QFrame()
        self.preview_frame.setObjectName("previewFrame")
        self.preview_frame.setFrameShape(QFrame.Shape.StyledPanel)
        preview_layout = QVBoxLayout(self.preview_frame)
        preview_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.preview_label = QLabel("输入链接后点击「获取封面」")
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setObjectName("previewLabel")
        self.preview_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self.preview_label.setMinimumHeight(280)
        preview_layout.addWidget(self.preview_label)
        layout.addWidget(self.preview_frame, stretch=1)

        # --- Info bar ---
        self.info_label = QLabel("")
        self.info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.info_label.setObjectName("infoLabel")
        self.info_label.setWordWrap(True)
        layout.addWidget(self.info_label)

        # --- Action buttons ---
        action_row = QHBoxLayout()
        action_row.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.save_btn = QPushButton("保存图片")
        self.save_btn.setEnabled(False)
        self.save_btn.clicked.connect(self._on_save)
        action_row.addWidget(self.save_btn)

        self.copy_btn = QPushButton("复制到剪贴板")
        self.copy_btn.setEnabled(False)
        self.copy_btn.clicked.connect(self._on_copy)
        action_row.addWidget(self.copy_btn)

        layout.addLayout(action_row)

        # --- Status bar ---
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("就绪")

    def _on_fetch(self):
        url = self.url_input.text().strip()
        if not url:
            self.status_bar.showMessage("请输入 YouTube 链接")
            return

        video_id = extract_video_id(url)
        if not video_id:
            self.status_bar.showMessage("无法识别的 YouTube 链接格式")
            return

        self.fetch_btn.setEnabled(False)
        self.save_btn.setEnabled(False)
        self.copy_btn.setEnabled(False)
        self.preview_label.setText("正在获取封面...")
        self.status_bar.showMessage(f"正在获取 {video_id} 的封面...")

        self._fetch_thread = FetchThread(video_id)
        self._fetch_thread.finished.connect(self._on_fetch_done)
        self._fetch_thread.error.connect(self._on_fetch_error)
        self._fetch_thread.start()

    def _on_fetch_done(self, result):
        self.fetch_btn.setEnabled(True)
        self._result = result

        if result is None:
            self.preview_label.setText("未能获取封面，该视频可能不存在或无法访问")
            self.info_label.setText("")
            self.status_bar.showMessage("获取失败")
            return

        # Display image
        image = QImage()
        image.loadFromData(result.image_data)
        pixmap = QPixmap.fromImage(image)

        if pixmap.isNull():
            self.preview_label.setText("图片加载失败")
            return

        # Scale to fit preview frame while keeping aspect ratio
        available = self.preview_frame.size()
        scaled = pixmap.scaled(
            available.width() - 16,
            available.height() - 16,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.preview_label.setPixmap(scaled)

        # Update info
        info_parts = [f"视频 ID: {result.video_id}", f"画质: {result.quality} ({result.resolution})"]
        if result.title:
            info_parts.insert(0, f"标题: {result.title}")
        self.info_label.setText("  |  ".join(info_parts))

        self.save_btn.setEnabled(True)
        self.copy_btn.setEnabled(True)
        self.status_bar.showMessage(f"封面获取成功 — {result.resolution}")

    def _on_fetch_error(self, error_msg):
        self.fetch_btn.setEnabled(True)
        self.preview_label.setText(f"网络错误: {error_msg}")
        self.status_bar.showMessage("获取失败 — 网络错误")

    def _on_save(self):
        if self._result is None:
            return
        default_name = f"{self._result.video_id}_thumbnail.jpg"
        path, _ = QFileDialog.getSaveFileName(
            self, "保存封面图片", default_name, "JPEG 图片 (*.jpg *.jpeg);;所有文件 (*)"
        )
        if path:
            with open(path, "wb") as f:
                f.write(self._result.image_data)
            self.status_bar.showMessage(f"已保存到 {path}")

    def _on_copy(self):
        if self._result is None:
            return
        pixmap = QPixmap()
        pixmap.loadFromData(self._result.image_data)
        clipboard = QApplication.clipboard()
        clipboard.setPixmap(pixmap, mode=QClipboard.Mode.Clipboard)
        self.status_bar.showMessage("封面已复制到剪贴板")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # Re-scale preview image on window resize
        if self._result:
            pixmap = QPixmap()
            pixmap.loadFromData(self._result.image_data)
            available = self.preview_frame.size()
            scaled = pixmap.scaled(
                available.width() - 16,
                available.height() - 16,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self.preview_label.setPixmap(scaled)

    @staticmethod
    def _stylesheet() -> str:
        return """
            QMainWindow { background: #1e1e2e; }
            QWidget { color: #cdd6f4; font-family: "Segoe UI", "Microsoft YaHei", sans-serif; font-size: 13px; }

            #appTitle { font-size: 20px; font-weight: bold; color: #f5c2e7; padding: 4px 0; }

            QLineEdit {
                background: #313244; border: 1px solid #45475a; border-radius: 8px;
                padding: 10px 14px; font-size: 14px; color: #cdd6f4;
            }
            QLineEdit:focus { border-color: #cba6f7; }

            QPushButton {
                background: #45475a; border: none; border-radius: 8px;
                padding: 10px 20px; font-size: 14px; font-weight: bold; color: #cdd6f4;
            }
            QPushButton:hover { background: #585b70; }
            QPushButton:pressed { background: #313244; }
            QPushButton:disabled { background: #313244; color: #6c7086; }

            #fetchBtn { background: #cba6f7; color: #1e1e2e; }
            #fetchBtn:hover { background: #ddb6f7; }
            #fetchBtn:disabled { background: #45475a; color: #6c7086; }

            #previewFrame {
                background: #181825; border: 2px dashed #45475a; border-radius: 12px;
            }
            #previewLabel { color: #6c7086; font-size: 15px; }

            #infoLabel { color: #a6adc8; font-size: 13px; padding: 4px 0; }

            QStatusBar { background: #181825; color: #a6adc8; font-size: 12px; }
        """


def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
