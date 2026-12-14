import re
import sys
from datetime import date
from typing import Optional

from PyQt6.QtCore import Qt, QDate, QBuffer, QIODevice, QPointF, QTimer, QRectF
from PyQt6.QtGui import QPixmap, QImage, QIcon, QPainter, QPen, QColor
from PyQt6.QtWidgets import (
    QApplication,
    QWidget,
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QScrollArea,
    QLabel,
    QLineEdit,
    QPushButton,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QMessageBox,
    QFrame,
    QFileDialog,
    QInputDialog,
    QMenu,
    QStyleOptionButton,
    QStyle,
)

import db as db_module
from db import (
    authenticate_user,
    verify_user_password,
    get_remembered_user,
    clear_remembered_user,
    get_agents,
    register_agent,
    delete_agent,
    get_categories,
    create_category,
    get_subjects,
    create_subject,
    update_subject,
    get_objects,
    create_object,
    create_deal_transaction,
    get_deals,
    update_deal_status,
)

PHONE_PATTERN = re.compile(r"^\+?[\d\s\-()]{7,20}$")


def is_valid_phone(phone: str) -> bool:
    """Проверяет, что строка похожа на номер телефона и содержит минимум 7 цифр."""
    cleaned = phone.strip()
    if not PHONE_PATTERN.match(cleaned):
        return False
    digits_count = sum(ch.isdigit() for ch in cleaned)
    return 7 <= digits_count <= 15


def make_filter_icon(size: int = 20, color_hex: str = "#F1F5F9") -> QIcon:
    """Рисует аккуратную векторную иконку воронки/фильтра."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color_hex), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)

    p1 = QPointF(size * 0.18, size * 0.22)
    p2 = QPointF(size * 0.82, size * 0.22)
    p3 = QPointF(size * 0.56, size * 0.52)
    p4 = QPointF(size * 0.56, size * 0.78)
    p5 = QPointF(size * 0.44, size * 0.78)
    p6 = QPointF(size * 0.44, size * 0.52)
    painter.drawPolygon([p1, p2, p3, p4, p5, p6])
    painter.end()
    return QIcon(pm)


def make_close_icon(size: int = 18, color_hex: str = "#E5E9F0") -> QIcon:
    """Рисует ровный крестик закрытия."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color_hex), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)

    pad = size * 0.24
    painter.drawLine(QPointF(pad, pad), QPointF(size - pad, size - pad))
    painter.drawLine(QPointF(size - pad, pad), QPointF(pad, size - pad))
    painter.end()
    return QIcon(pm)


class RememberCheckBox(QCheckBox):
    """Чекбокс с гарантированной отрисовкой галочки поверх индикатора."""

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.isChecked():
            return

        opt = QStyleOptionButton()
        self.initStyleOption(opt)
        ind_rect: QRectF = QRectF(self.style().subElementRect(QStyle.SubElement.SE_CheckBoxIndicator, opt, self))
        if ind_rect.width() <= 0 or ind_rect.height() <= 0:
            ind_rect = QRectF(0.0, (self.height() - 18.0) / 2.0, 18.0, 18.0)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        pen = QPen(QColor("#FFFFFF"), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)

        x = ind_rect.left()
        y = ind_rect.top()
        w = ind_rect.width()
        h = ind_rect.height()

        p1 = QPointF(x + w * 0.24, y + h * 0.53)
        p2 = QPointF(x + w * 0.44, y + h * 0.73)
        p3 = QPointF(x + w * 0.78, y + h * 0.30)
        painter.drawLine(p1, p2)
        painter.drawLine(p2, p3)
        painter.end()


APP_STYLESHEET = """
QWidget {
    background-color: #1E242B;
    color: #E5E9F0;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 13px;
}
QLineEdit, QComboBox, QDateEdit {
    background-color: #2A323C;
    color: #F1F5F9;
    border: 1px solid #434C5E;
    border-radius: 8px;
    padding: 7px 10px;
    selection-background-color: #3B82F6;
    selection-color: #FFFFFF;
}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus {
    border: 1.5px solid #60A5FA;
}
QComboBox QAbstractItemView {
    background-color: #2A323C;
    color: #F1F5F9;
    border: 1px solid #434C5E;
    selection-background-color: #3B82F6;
}
QCheckBox {
    spacing: 8px;
    color: #D8DEE9;
    background: transparent;
}
QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border: 1.5px solid #64748B;
    border-radius: 4px;
    background-color: #2A323C;
}
QCheckBox::indicator:checked {
    background-color: #2F5D8A;
    border: 1.5px solid #60A5FA;
}
QPushButton {
    background-color: #2B333E;
    color: #E5E9F0;
    border: 1px solid #434C5E;
    border-radius: 8px;
    padding: 8px 15px;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #353F4D;
    border-color: #64748B;
}
QPushButton:pressed {
    background-color: #232932;
}
QPushButton:disabled {
    background-color: #222830;
    color: #64748B;
    border-color: #323944;
}
QPushButton#PrimaryBtn {
    background-color: #2F5D8A;
    color: #FFFFFF;
    border: 1px solid #3B72A8;
    font-weight: 600;
}
QPushButton#PrimaryBtn:hover {
    background-color: #3F7EB8;
    border-color: #93C5FD;
}
QPushButton#PrimaryBtn:pressed {
    background-color: #254A6E;
}
QPushButton#CardActionBtn {
    background-color: #2F5D8A;
    color: #FFFFFF;
    border: 1px solid #4C86BF;
    border-radius: 8px;
    font-weight: 600;
}
QPushButton#CardActionBtn:hover {
    background-color: #4283C2;
    border: 2px solid #BAE6FD;
}
QPushButton#CardActionBtn:pressed {
    background-color: #224466;
    border: 1px solid #60A5FA;
}
QPushButton#NavBtn {
    background-color: #2A323C;
    color: #E5E9F0;
    border: 1px solid #3B4452;
    border-radius: 8px;
    padding: 10px 14px;
    text-align: left;
    font-weight: 500;
}
QPushButton#NavBtn:hover {
    background-color: #343F4C;
    border-color: #5C6B80;
}
QPushButton#IconBtn {
    background-color: #2B333E;
    color: #F1F5F9;
    border: 1px solid #434C5E;
    border-radius: 8px;
    font-size: 18px;
    font-weight: 600;
    padding: 4px 8px;
}
QPushButton#IconBtn:hover {
    background-color: #36414F;
    border-color: #60A5FA;
}
QFrame#ItemCard {
    background-color: #262D36;
    border: 1px solid #3B4452;
    border-radius: 12px;
}
QFrame#ItemCard:hover {
    background-color: #2D3641;
    border-color: #60A5FA;
}
QFrame#DealCard {
    background-color: #252C35;
    border: 1px solid #3E4856;
    border-radius: 12px;
}
QLabel#DealFieldBox {
    background-color: #1E242B;
    border: 1px solid #3B4452;
    border-radius: 8px;
    padding: 7px 10px;
    color: #E5E9F0;
}
QFrame#SideDrawer {
    background-color: #232931;
    border-right: 1px solid #38414E;
}
QFrame#PhotoSlot {
    background-color: #262D36;
    border: 1px dashed #4C566A;
    border-radius: 10px;
}
QScrollArea {
    background: transparent;
    border: none;
}
"""


def format_price(value) -> str:
    """Форматирует цену в читаемый вид в рублях."""
    try:
        num = float(value)
        return f"{num:,.2f}".replace(",", " ").replace(".", ",") + " ₽"
    except (TypeError, ValueError):
        return str(value)


def image_file_to_storage_bytes(file_path: str) -> bytes:
    """Конвертирует изображение в PNG или WebP (если файл .webp и поддерживается формат) для сохранения в BYTEA."""
    pixmap = QPixmap(file_path)
    if pixmap.isNull():
        raise ValueError("Не удалось загрузить выбранный файл изображения.")
    image: QImage = pixmap.toImage()

    ext = file_path.rsplit(".", 1)[-1].lower() if "." in file_path else ""
    target_fmt = "WEBP" if ext == "webp" else "PNG"

    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    ok = image.save(buffer, target_fmt)
    buffer.close()

    if not ok and target_fmt == "WEBP":
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        ok = image.save(buffer, "PNG")
        buffer.close()

    if not ok:
        raise ValueError("Не удалось преобразовать изображение для сохранения.")
    return bytes(buffer.data())


def image_file_to_png_bytes(file_path: str) -> bytes:
    """Сохранённый алиас для обратной совместимости."""
    return image_file_to_storage_bytes(file_path)


def set_pixmap_into_label(label: QLabel, raw_bytes, empty_text: str) -> None:
    """Отображает байты изображения (PNG, WebP и др.) в QLabel с сохранением пропорций."""
    if raw_bytes:
        pixmap = QPixmap()
        data = bytes(raw_bytes)
        if pixmap.loadFromData(data):
            w = max(70, label.width() - 10)
            h = max(60, label.height() - 10)
            scaled = pixmap.scaled(
                w,
                h,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            label.setPixmap(scaled)
            label.setText("")
            return
    label.setPixmap(QPixmap())
    label.setText(empty_text)


def status_badge_style(status: str) -> str:
    """Возвращает спокойный бейдж статуса для тёмной темы."""
    if status in ("Доступен", "Сделка завершена"):
        return (
            "background-color: #1E3A2F; color: #86EFAC; "
            "border: 1px solid #2D5A47; border-radius: 6px; padding: 2px 7px; font-weight: 600;"
        )
    if status in ("В сделке", "В работе", "Новая заявка"):
        return (
            "background-color: #3B301E; color: #FCD34D; "
            "border: 1px solid #5C492B; border-radius: 6px; padding: 2px 7px; font-weight: 600;"
        )
    return (
        "background-color: #2D3540; color: #CBD5E1; "
        "border: 1px solid #434E5E; border-radius: 6px; padding: 2px 7px; font-weight: 600;"
    )


def is_admin(user: dict) -> bool:
    return user.get("role") == "Администратор"


def confirm_admin_password(parent: QWidget, admin_user: dict, target_label: str) -> bool:
    """Запрашивает пароль текущего администратора перед удалением агента."""
    pwd, ok = QInputDialog.getText(
        parent,
        "Подтверждение удаления агента",
        f"Для удаления агента «{target_label}» введите пароль от аккаунта администратора ({admin_user['login']}):",
        QLineEdit.EchoMode.Password,
    )
    if not ok:
        return False
    if not pwd:
        QMessageBox.warning(parent, "Внимание", "Пароль не введён.")
        return False
    try:
        valid = verify_user_password(admin_user["id"], pwd)
    except Exception as exc:
        QMessageBox.critical(parent, "Ошибка", f"Не удалось проверить пароль:\n{exc}")
        return False
    if not valid:
        QMessageBox.warning(parent, "Ошибка доступа", "Неверный пароль администратора. Удаление отменено.")
        return False
    return True


# =====================================================================
# 1. ВХОД В АККАУНТ
# =====================================================================
class LoginWindow(QWidget):
    def __init__(self, auto_login: bool = True):
        super().__init__()
        self.main_window: Optional["MainMenuWindow"] = None
        self.auto_login = auto_login
        self.setWindowTitle("Вход в аккаунт")
        self.resize(500, 380)
        self._init_ui()
        if self.auto_login:
            QTimer.singleShot(0, self._try_auto_login)

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(42, 28, 42, 28)
        layout.setSpacing(10)

        title = QLabel("Вход в аккаунт")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 21px; font-weight: 600; margin-bottom: 8px;")

        login_lbl = QLabel("Логин")
        login_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        login_lbl.setStyleSheet("font-size: 14px; color: #CBD5E1;")

        self.login_input = QLineEdit()
        self.login_input.setPlaceholderText("Введите логин")

        password_lbl = QLabel("Пароль")
        password_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        password_lbl.setStyleSheet("font-size: 14px; color: #CBD5E1; margin-top: 6px;")

        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText("Введите пароль")
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.returnPressed.connect(self._handle_login)

        bottom_row = QHBoxLayout()
        bottom_row.setContentsMargins(0, 14, 0, 0)

        self.remember_checkbox = RememberCheckBox("Запомнить аккаунт")

        self.login_btn = QPushButton("Войти в аккаунт")
        self.login_btn.setObjectName("PrimaryBtn")
        self.login_btn.setMinimumHeight(38)
        self.login_btn.setMinimumWidth(160)
        self.login_btn.clicked.connect(self._handle_login)

        bottom_row.addWidget(self.remember_checkbox)
        bottom_row.addStretch()
        bottom_row.addWidget(self.login_btn)

        layout.addWidget(title)
        layout.addWidget(login_lbl)
        layout.addWidget(self.login_input)
        layout.addWidget(password_lbl)
        layout.addWidget(self.password_input)
        layout.addStretch()
        layout.addLayout(bottom_row)

    def _try_auto_login(self):
        try:
            user = get_remembered_user()
        except Exception:
            user = None

        if user:
            self._open_main_window(user)
        else:
            self.show()

    def _open_main_window(self, user: dict):
        self.hide()
        self.main_window = MainMenuWindow(user, on_logout=self._on_logout)
        self.main_window.show()

    def _handle_login(self):
        login = self.login_input.text().strip()
        password = self.password_input.text()
        remember = self.remember_checkbox.isChecked()

        if not login or not password:
            QMessageBox.warning(self, "Внимание", "Введите логин и пароль.")
            return

        try:
            user = authenticate_user(login, password, remember_me=remember)
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка подключения к БД", f"Не удалось выполнить вход:\n{exc}")
            return

        if not user:
            QMessageBox.warning(self, "Ошибка входа", "Неверный логин или пароль.")
            return

        self.password_input.clear()
        self._open_main_window(user)

    def _on_logout(self):
        self.login_input.clear()
        self.password_input.clear()
        self.remember_checkbox.setChecked(False)
        self.show()


# =====================================================================
# 2. КАРТОЧКА ОБЪЕКТА
# =====================================================================
class ObjectCardDialog(QDialog):
    def __init__(self, obj_data: dict, current_user: dict, parent=None):
        super().__init__(parent)
        self.obj_data = obj_data
        self.current_user = current_user
        self.deal_created = False
        self.open_offer_requested = False
        self.setWindowTitle(obj_data["title"])
        self.resize(600, 510)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 18, 24, 22)
        layout.setSpacing(14)

        top_row = QHBoxLayout()
        top_row.addStretch()
        title_lbl = QLabel(self.obj_data["title"])
        title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_lbl.setWordWrap(True)
        title_lbl.setStyleSheet("font-size: 19px; font-weight: 600;")
        top_row.addWidget(title_lbl, stretch=4)

        close_btn = QPushButton()
        close_btn.setObjectName("IconBtn")
        close_btn.setIcon(make_close_icon(18, "#E5E9F0"))
        close_btn.setFixedSize(36, 36)
        close_btn.clicked.connect(self.reject)
        top_row.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignRight)

        photos_row = QHBoxLayout()
        photos_row.setSpacing(20)

        self.photo1_lbl = QLabel()
        self.photo1_lbl.setObjectName("PhotoSlot")
        self.photo1_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.photo1_lbl.setFixedSize(205, 165)
        self.photo1_lbl.setStyleSheet("color: #94A3B8;")

        self.photo2_lbl = QLabel()
        self.photo2_lbl.setObjectName("PhotoSlot")
        self.photo2_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.photo2_lbl.setFixedSize(205, 165)
        self.photo2_lbl.setStyleSheet("color: #94A3B8;")

        photos_row.addStretch()
        photos_row.addWidget(self.photo1_lbl)
        photos_row.addWidget(self.photo2_lbl)
        photos_row.addStretch()

        chars_header = QLabel("Характеристики объекта")
        chars_header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        chars_header.setStyleSheet("font-size: 15px; font-weight: 600; color: #93C5FD;")

        phone_str = f", тел.: {self.obj_data['subject_phone']}" if self.obj_data.get("subject_phone") else ""
        desc_str = self.obj_data.get("description") or "Описание отсутствует"
        chars_text = (
            f"Цена: {format_price(self.obj_data['price'])}  |  "
            f"Статус: {self.obj_data['status']}\n"
            f"Категория: {self.obj_data['category_name']} ({self.obj_data['comfort_class']})\n"
            f"Субъект: {self.obj_data['subject_name']} ({self.obj_data['subject_type']}{phone_str})\n"
            f"Описание: {desc_str}"
        )
        chars_body = QLabel(chars_text)
        chars_body.setAlignment(Qt.AlignmentFlag.AlignCenter)
        chars_body.setWordWrap(True)
        chars_body.setStyleSheet(
            "background-color: #262D36; border: 1px solid #3B4452; "
            "border-radius: 10px; padding: 12px; color: #E2E8F0;"
        )

        btn_row = QHBoxLayout()
        self.offer_btn = QPushButton("Оформить заявку")
        self.offer_btn.setObjectName("CardActionBtn")
        self.offer_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.offer_btn.setMinimumHeight(38)
        self.offer_btn.setMinimumWidth(180)
        self.offer_btn.clicked.connect(self._request_offer)
        btn_row.addStretch()
        btn_row.addWidget(self.offer_btn)
        btn_row.addStretch()

        layout.addLayout(top_row)
        layout.addLayout(photos_row)
        layout.addWidget(chars_header)
        layout.addWidget(chars_body)
        layout.addStretch()
        layout.addLayout(btn_row)

        photo1_bytes = self.obj_data.get("photo_png")
        photo2_bytes = self.obj_data.get("photo2_png")
        set_pixmap_into_label(self.photo1_lbl, photo1_bytes, "1 Фото объекта")
        set_pixmap_into_label(self.photo2_lbl, photo2_bytes, "2 Фото объекта")

    def _request_offer(self):
        current_status = self.obj_data.get("status", "")
        if current_status != "Доступен":
            QMessageBox.warning(
                self,
                "Объект недоступен",
                f"Объект не доступен для оформления заявки (текущий статус: «{current_status}»).",
            )
            return
        self.open_offer_requested = True
        self.close()


# =====================================================================
# 3. ОФОРМЛЕНИЕ ЗАЯВКИ
# =====================================================================
class OfferDialog(QDialog):
    def __init__(self, obj_data: dict, current_user: dict, parent=None):
        super().__init__(parent)
        self.obj_data = obj_data
        self.current_user = current_user
        self.deal_created = False
        self.setWindowTitle("Оформление заявки")
        self.resize(500, 340)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(36, 24, 36, 24)
        layout.setSpacing(12)

        title = QLabel("Оформление заявки")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 19px; font-weight: 600;")

        obj_name = QLabel(f"Название выбранного объекта: {self.obj_data['title']}")
        obj_name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        obj_name.setWordWrap(True)
        obj_name.setStyleSheet("color: #93C5FD; font-weight: 500;")

        buyer_lbl = QLabel("Данные покупателя")
        buyer_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        buyer_lbl.setStyleSheet("color: #CBD5E1; margin-top: 4px;")

        self.client_name_input = QLineEdit()
        self.client_name_input.setPlaceholderText("Введите ФИО клиента")

        self.client_phone_input = QLineEdit()
        self.client_phone_input.setPlaceholderText("+7 (999) 123-45-67")
        self.client_phone_input.returnPressed.connect(self._submit_offer)

        btn_row = QHBoxLayout()
        submit_btn = QPushButton("Оформить")
        submit_btn.setObjectName("PrimaryBtn")
        submit_btn.setMinimumHeight(38)
        submit_btn.setMinimumWidth(150)
        submit_btn.clicked.connect(self._submit_offer)
        btn_row.addStretch()
        btn_row.addWidget(submit_btn)
        btn_row.addStretch()

        layout.addWidget(title)
        layout.addWidget(obj_name)
        layout.addWidget(buyer_lbl)
        layout.addWidget(self.client_name_input)
        layout.addWidget(self.client_phone_input)
        layout.addStretch()
        layout.addLayout(btn_row)

    def _submit_offer(self):
        client_name = self.client_name_input.text().strip()
        client_phone = self.client_phone_input.text().strip()

        if not client_name or not client_phone:
            QMessageBox.warning(self, "Внимание", "Заполните ФИО и номер телефона клиента.")
            return

        if not is_valid_phone(client_phone):
            QMessageBox.warning(
                self,
                "Некорректный телефон",
                "Введите корректный номер телефона (минимум 7 цифр, например: +7 999 123-45-67).",
            )
            return

        try:
            deal_id = create_deal_transaction(
                object_id=self.obj_data["id"],
                user_id=self.current_user["id"],
                client_name=client_name,
                client_phone=client_phone,
                new_object_status="В сделке",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка оформления", f"Не удалось оформить заявку:\n{exc}")
            return

        self.deal_created = True
        QMessageBox.information(
            self,
            "Заявка оформлена",
            f"Заявка №{deal_id} создана, статус объекта обновлён на «В сделке».",
        )
        self.accept()


# =====================================================================
# 4. ЗАГРУЗКА / РЕДАКТИРОВАНИЕ ОБЪЕКТА НЕДВИЖИМОСТИ (ТОЛЬКО АДМИНИСТРАТОР)
# =====================================================================
class LoadObjectDialog(QDialog):
    def __init__(self, parent=None, edit_data: Optional[dict] = None):
        super().__init__(parent)
        self.edit_data = edit_data
        is_edit = edit_data is not None
        self.photo1_bytes: Optional[bytes] = edit_data.get("photo_png") if is_edit else None
        self.photo2_bytes: Optional[bytes] = edit_data.get("photo2_png") if is_edit else None
        self.setWindowTitle("Изменение объекта недвижимости" if is_edit else "Загрузка объекта недвижимости")
        self.resize(640, 430)
        self._init_ui(is_edit=is_edit)
        self._load_refs()
        if is_edit:
            self.title_input.setText(edit_data.get("title", ""))
            self.desc_input.setText(edit_data.get("description") or "")
            cat_idx = self.category_combo.findData(edit_data.get("category_id"))
            if cat_idx >= 0:
                self.category_combo.setCurrentIndex(cat_idx)
            subj_idx = self.subject_combo.findData(edit_data.get("subject_id"))
            if subj_idx >= 0:
                self.subject_combo.setCurrentIndex(subj_idx)
            if edit_data.get("price") is not None:
                self.price_input.setText(str(edit_data.get("price")))
            selected_style = (
                "background-color: #273B52; color: #93C5FD; border: 1px solid #60A5FA; "
                "border-radius: 10px; font-size: 12px; font-weight: 600;"
            )
            if self.photo1_bytes:
                self.photo1_btn.setText("Фото 1 загружено\n(изменить)")
                self.photo1_btn.setStyleSheet(selected_style)
            if self.photo2_bytes:
                self.photo2_btn.setText("Фото 2 загружено\n(изменить)")
                self.photo2_btn.setStyleSheet(selected_style)

    def _init_ui(self, is_edit: bool):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 22)
        layout.setSpacing(14)

        title = QLabel("Изменение объекта недвижимости" if is_edit else "Загрузка объекта недвижимости")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 19px; font-weight: 600;")

        body_row = QHBoxLayout()
        body_row.setSpacing(24)

        left_col = QVBoxLayout()
        left_col.setSpacing(10)

        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText("Название объекта")

        self.desc_input = QLineEdit()
        self.desc_input.setPlaceholderText("Описание")

        self.category_combo = QComboBox()
        self.subject_combo = QComboBox()

        self.price_input = QLineEdit()
        self.price_input.setPlaceholderText("Цена")

        left_col.addWidget(self.title_input)
        left_col.addWidget(self.desc_input)
        left_col.addWidget(self.category_combo)
        left_col.addWidget(self.subject_combo)
        left_col.addWidget(self.price_input)

        right_col = QVBoxLayout()
        right_col.setSpacing(12)

        slot_style = (
            "background-color: #262D36; color: #94A3B8; border: 1px dashed #4C566A; "
            "border-radius: 10px; font-size: 12px;"
        )
        self.photo1_btn = QPushButton("Фото объекта\n(выбрать файл)")
        self.photo1_btn.setFixedSize(170, 128)
        self.photo1_btn.setStyleSheet(slot_style)
        self.photo1_btn.clicked.connect(lambda: self._pick_photo(slot=1))

        self.photo2_btn = QPushButton("Фото объекта\n(выбрать файл)")
        self.photo2_btn.setFixedSize(170, 128)
        self.photo2_btn.setStyleSheet(slot_style)
        self.photo2_btn.clicked.connect(lambda: self._pick_photo(slot=2))

        right_col.addWidget(self.photo1_btn)
        right_col.addWidget(self.photo2_btn)

        body_row.addLayout(left_col, stretch=3)
        body_row.addLayout(right_col, stretch=1)

        btn_row = QHBoxLayout()
        self.submit_btn = QPushButton("Сохранить" if is_edit else "Загрузить")
        self.submit_btn.setObjectName("PrimaryBtn")
        self.submit_btn.setMinimumHeight(38)
        self.submit_btn.setMinimumWidth(220)
        self.submit_btn.clicked.connect(self._handle_load)
        btn_row.addStretch()
        btn_row.addWidget(self.submit_btn)
        btn_row.addStretch()

        layout.addWidget(title)
        layout.addLayout(body_row)
        layout.addStretch()
        layout.addLayout(btn_row)

    def _load_refs(self):
        self.category_combo.clear()
        self.category_combo.addItem("Категория недвижимости", None)
        for cat in get_categories():
            self.category_combo.addItem(cat["name"], cat["id"])

        self.subject_combo.clear()
        self.subject_combo.addItem("Субъект недвижимости", None)
        for subj in get_subjects():
            self.subject_combo.addItem(subj["name"], subj["id"])

    def _pick_photo(self, slot: int):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите фото объекта",
            "",
            "Изображения (*.png *.jpg *.jpeg *.bmp *.webp)",
        )
        if not path:
            return
        try:
            photo_bytes = image_file_to_storage_bytes(path)
        except Exception as exc:
            QMessageBox.warning(self, "Ошибка файла", str(exc))
            return

        selected_style = (
            "background-color: #273B52; color: #93C5FD; border: 1px solid #60A5FA; "
            "border-radius: 10px; font-size: 12px; font-weight: 600;"
        )
        if slot == 1:
            self.photo1_bytes = photo_bytes
            self.photo1_btn.setText("Фото 1 выбрано\n(изменить)")
            self.photo1_btn.setStyleSheet(selected_style)
        else:
            self.photo2_bytes = photo_bytes
            self.photo2_btn.setText("Фото 2 выбрано\n(изменить)")
            self.photo2_btn.setStyleSheet(selected_style)

    def _handle_load(self):
        title = self.title_input.text().strip()
        desc = self.desc_input.text().strip()
        category_id = self.category_combo.currentData()
        subject_id = self.subject_combo.currentData()
        price_raw = self.price_input.text().strip().replace(" ", "").replace(",", ".")

        if not title:
            QMessageBox.warning(self, "Внимание", "Введите название объекта.")
            return
        if category_id is None:
            QMessageBox.warning(self, "Внимание", "Выберите категорию недвижимости.")
            return
        if subject_id is None:
            QMessageBox.warning(self, "Внимание", "Выберите субъект недвижимости.")
            return

        try:
            price = float(price_raw)
            if price < 0:
                raise ValueError()
        except ValueError:
            QMessageBox.warning(self, "Внимание", "Введите корректную цену (неотрицательное число).")
            return

        try:
            if self.edit_data:
                update_fn = getattr(db_module, "update_object", None)
                if callable(update_fn):
                    current_status = self.edit_data.get("status") or "Доступен"
                    update_fn(
                        object_id=self.edit_data["id"],
                        title=title,
                        description=desc or None,
                        price=price,
                        category_id=category_id,
                        subject_id=subject_id,
                        photo_png=self.photo1_bytes,
                        photo2_png=self.photo2_bytes,
                        status=current_status,
                    )
                else:
                    QMessageBox.information(
                        self,
                        "Информация",
                        "В модуле db.py пока нет функции update_object.",
                    )
                    return
                QMessageBox.information(self, "Готово", "Данные объекта обновлены.")
            else:
                create_object(
                    title=title,
                    description=desc or None,
                    price=price,
                    category_id=category_id,
                    subject_id=subject_id,
                    photo_png=self.photo1_bytes,
                    photo2_png=self.photo2_bytes,
                    status="Доступен",
                )
                QMessageBox.information(self, "Готово", "Объект недвижимости добавлен в каталог.")
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка сохранения", f"Не удалось сохранить объект:\n{exc}")
            return

        self.accept()


# =====================================================================
# 5. КАТЕГОРИИ (ПРОСМОТР — ВСЕМ, ДОБАВЛЕНИЕ/ПКМ — ТОЛЬКО АДМИНИСТРАТОРУ)
# =====================================================================
class AddCategoryDialog(QDialog):
    def __init__(self, parent=None, edit_data: Optional[dict] = None):
        super().__init__(parent)
        self.edit_data = edit_data
        is_edit = edit_data is not None
        self.setWindowTitle("Редактирование категории" if is_edit else "Добавление категории")
        self.resize(480, 330)
        self._init_ui(is_edit=is_edit)
        if is_edit:
            self.name_input.setText(edit_data.get("name", ""))
            self.class_input.setText(edit_data.get("comfort_class", ""))

    def _init_ui(self, is_edit: bool):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 24, 40, 24)
        layout.setSpacing(10)

        title = QLabel("Редактирование категории" if is_edit else "Добавление категории")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 19px; font-weight: 600; margin-bottom: 6px;")

        name_lbl = QLabel("Название категории")
        name_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        name_lbl.setStyleSheet("color: #CBD5E1;")

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Введите название")

        class_lbl = QLabel("Класс категории")
        class_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        class_lbl.setStyleSheet("color: #CBD5E1; margin-top: 6px;")

        self.class_input = QLineEdit()
        self.class_input.setPlaceholderText("Введите класс комфорта категории")
        self.class_input.returnPressed.connect(self._save)

        btn_row = QHBoxLayout()
        add_btn = QPushButton("Сохранить" if is_edit else "Добавить")
        add_btn.setObjectName("PrimaryBtn")
        add_btn.setMinimumHeight(38)
        add_btn.setMinimumWidth(150)
        add_btn.clicked.connect(self._save)
        btn_row.addStretch()
        btn_row.addWidget(add_btn)
        btn_row.addStretch()

        layout.addWidget(title)
        layout.addWidget(name_lbl)
        layout.addWidget(self.name_input)
        layout.addWidget(class_lbl)
        layout.addWidget(self.class_input)
        layout.addStretch()
        layout.addLayout(btn_row)

    def _save(self):
        name = self.name_input.text().strip()
        comfort_class = self.class_input.text().strip()
        if not name or not comfort_class:
            QMessageBox.warning(self, "Внимание", "Заполните название и класс категории.")
            return
        try:
            if self.edit_data:
                update_fn = getattr(db_module, "update_category", None)
                if callable(update_fn):
                    update_fn(category_id=self.edit_data["id"], name=name, comfort_class=comfort_class)
                else:
                    QMessageBox.information(
                        self,
                        "Информация",
                        "В модуле db.py пока нет функции update_category.",
                    )
                    return
            else:
                create_category(name=name, comfort_class=comfort_class)
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить категорию:\n{exc}")
            return
        self.accept()


class CategoriesDialog(QDialog):
    def __init__(self, current_user: dict, parent=None):
        super().__init__(parent)
        self.current_user = current_user
        self.setWindowTitle("Список категорий")
        self.resize(520, 370)
        self._init_ui()
        self._refresh()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 20, 26, 22)
        layout.setSpacing(12)

        top = QHBoxLayout()
        top.addStretch()
        title = QLabel("Список категорий")
        title.setStyleSheet("font-size: 19px; font-weight: 600;")
        top.addWidget(title)
        top.addStretch()

        plus_btn = QPushButton("+")
        plus_btn.setObjectName("IconBtn")
        plus_btn.setFixedSize(36, 36)
        plus_btn.clicked.connect(self._open_add)
        plus_btn.setVisible(is_admin(self.current_user))
        top.addWidget(plus_btn)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.list_layout.setSpacing(8)
        scroll.setWidget(self.list_container)

        layout.addLayout(top)
        layout.addWidget(scroll)

    def _refresh(self):
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        categories = get_categories()
        if not categories:
            empty = QLabel("Категории пока не добавлены")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setStyleSheet("color: #94A3B8;")
            self.list_layout.addWidget(empty)
            return

        for idx, cat in enumerate(categories, start=1):
            row = QFrame()
            row.setObjectName("ItemCard")
            rl = QHBoxLayout(row)
            rl.setContentsMargins(14, 10, 14, 10)
            lbl = QLabel(f"Категория {idx}:  <b>{cat['name']}</b>  <span style='color:#94A3B8;'>({cat['comfort_class']})</span>")
            rl.addWidget(lbl)

            if is_admin(self.current_user):
                row.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
                row.customContextMenuRequested.connect(lambda pos, c=cat, w=row: self._on_context_menu(w, pos, c))

            self.list_layout.addWidget(row)

    def _on_context_menu(self, widget: QFrame, pos, cat: dict):
        if not is_admin(self.current_user):
            return
        menu = QMenu(self)
        edit_act = menu.addAction("Редактировать")
        del_act = menu.addAction("Удалить")
        chosen = menu.exec(widget.mapToGlobal(pos))
        if chosen == edit_act:
            if AddCategoryDialog(self, edit_data=cat).exec() == QDialog.DialogCode.Accepted:
                self._refresh()
        elif chosen == del_act:
            del_fn = getattr(db_module, "delete_category", None)
            if callable(del_fn):
                ans = QMessageBox.question(
                    self,
                    "Удаление категории",
                    f"Удалить категорию «{cat['name']}»?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                )
                if ans == QMessageBox.StandardButton.Yes:
                    try:
                        del_fn(cat["id"])
                        self._refresh()
                    except Exception as exc:
                        QMessageBox.critical(self, "Ошибка", f"Не удалось удалить категорию:\n{exc}")
            else:
                QMessageBox.information(
                    self,
                    "Информация",
                    "В модуле db.py пока нет функции delete_category.",
                )

    def _open_add(self):
        if not is_admin(self.current_user):
            return
        if AddCategoryDialog(self).exec() == QDialog.DialogCode.Accepted:
            self._refresh()


# =====================================================================
# 6. СУБЪЕКТЫ (ПРОСМОТР — ВСЕМ, ДОБАВЛЕНИЕ/ПКМ — ТОЛЬКО АДМИНИСТРАТОРУ)
# =====================================================================
class AddSubjectDialog(QDialog):
    def __init__(self, parent=None, edit_data: Optional[dict] = None):
        super().__init__(parent)
        self.edit_data = edit_data
        is_edit = edit_data is not None
        self.setWindowTitle("Редактирование субъекта" if is_edit else "Добавление субъекта")
        self.resize(480, 390 if is_edit else 330)
        self._init_ui(is_edit=is_edit)
        if is_edit:
            self.name_input.setText(edit_data.get("name", ""))
            self.type_combo.setCurrentText(edit_data.get("subject_type", ""))
            self.phone_input.setText(edit_data.get("phone") or "")
            self.notes_input.setText(edit_data.get("notes") or "")

    def _init_ui(self, is_edit: bool):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 24, 40, 24)
        layout.setSpacing(10)

        title = QLabel("Редактирование субъекта" if is_edit else "Добавление субъекта")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 19px; font-weight: 600; margin-bottom: 6px;")

        name_lbl = QLabel("Название субъекта")
        name_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        name_lbl.setStyleSheet("color: #CBD5E1;")

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Введите название")

        type_lbl = QLabel("Тип субъекта")
        type_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        type_lbl.setStyleSheet("color: #CBD5E1; margin-top: 6px;")

        self.type_combo = QComboBox()
        self.type_combo.setEditable(True)
        self.type_combo.addItems([
            "Тип субъекта",
            "Физическое лицо",
            "Юридическое лицо",
            "Застройщик / Собственник",
        ])

        self.phone_input = QLineEdit()
        self.phone_input.setPlaceholderText("Телефон (например, +7 999 123-45-67)")
        self.phone_input.setVisible(is_edit)

        self.notes_input = QLineEdit()
        self.notes_input.setPlaceholderText("Примечания (необязательно)")
        self.notes_input.setVisible(is_edit)

        btn_row = QHBoxLayout()
        add_btn = QPushButton("Сохранить" if is_edit else "Добавить")
        add_btn.setObjectName("PrimaryBtn")
        add_btn.setMinimumHeight(38)
        add_btn.setMinimumWidth(150)
        add_btn.clicked.connect(self._save)
        btn_row.addStretch()
        btn_row.addWidget(add_btn)
        btn_row.addStretch()

        layout.addWidget(title)
        layout.addWidget(name_lbl)
        layout.addWidget(self.name_input)
        layout.addWidget(type_lbl)
        layout.addWidget(self.type_combo)
        layout.addWidget(self.phone_input)
        layout.addWidget(self.notes_input)
        layout.addStretch()
        layout.addLayout(btn_row)

    def _save(self):
        name = self.name_input.text().strip()
        subj_type = self.type_combo.currentText().strip()
        phone = self.phone_input.text().strip() if self.phone_input.isVisible() else None
        notes = self.notes_input.text().strip() if self.notes_input.isVisible() else None
        if not name or not subj_type or subj_type == "Тип субъекта":
            QMessageBox.warning(self, "Внимание", "Введите название и выберите тип субъекта.")
            return
        if phone and not is_valid_phone(phone):
            QMessageBox.warning(
                self,
                "Некорректный телефон",
                "Введите корректный номер телефона (минимум 7 цифр, например: +7 999 123-45-67).",
            )
            return
        try:
            if self.edit_data:
                update_subject(
                    subject_id=self.edit_data["id"],
                    name=name,
                    subject_type=subj_type,
                    phone=phone,
                    notes=notes,
                )
            else:
                create_subject(name=name, subject_type=subj_type)
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить субъект:\n{exc}")
            return
        self.accept()


class SubjectsDialog(QDialog):
    def __init__(self, current_user: dict, parent=None):
        super().__init__(parent)
        self.current_user = current_user
        self.setWindowTitle("Список субъектов")
        self.resize(520, 370)
        self._init_ui()
        self._refresh()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 20, 26, 22)
        layout.setSpacing(12)

        top = QHBoxLayout()
        top.addStretch()
        title = QLabel("Список субъектов")
        title.setStyleSheet("font-size: 19px; font-weight: 600;")
        top.addWidget(title)
        top.addStretch()

        plus_btn = QPushButton("+")
        plus_btn.setObjectName("IconBtn")
        plus_btn.setFixedSize(36, 36)
        plus_btn.clicked.connect(self._open_add)
        plus_btn.setVisible(is_admin(self.current_user))
        top.addWidget(plus_btn)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.list_layout.setSpacing(8)
        scroll.setWidget(self.list_container)

        layout.addLayout(top)
        layout.addWidget(scroll)

    def _refresh(self):
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        subjects = get_subjects()
        if not subjects:
            empty = QLabel("Субъекты пока не добавлены")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setStyleSheet("color: #94A3B8;")
            self.list_layout.addWidget(empty)
            return

        for idx, subj in enumerate(subjects, start=1):
            row = QFrame()
            row.setObjectName("ItemCard")
            rl = QHBoxLayout(row)
            rl.setContentsMargins(14, 10, 14, 10)
            lbl = QLabel(f"Субъект {idx}:  <b>{subj['name']}</b>  <span style='color:#94A3B8;'>— {subj['subject_type']}</span>")
            rl.addWidget(lbl)

            if is_admin(self.current_user):
                row.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
                row.customContextMenuRequested.connect(lambda pos, s=subj, w=row: self._on_context_menu(w, pos, s))

            self.list_layout.addWidget(row)

    def _on_context_menu(self, widget: QFrame, pos, subj: dict):
        if not is_admin(self.current_user):
            return
        menu = QMenu(self)
        edit_act = menu.addAction("Редактировать")
        del_act = menu.addAction("Удалить")
        chosen = menu.exec(widget.mapToGlobal(pos))
        if chosen == edit_act:
            if AddSubjectDialog(self, edit_data=subj).exec() == QDialog.DialogCode.Accepted:
                self._refresh()
        elif chosen == del_act:
            del_fn = getattr(db_module, "delete_subject", None)
            if callable(del_fn):
                ans = QMessageBox.question(
                    self,
                    "Удаление субъекта",
                    f"Удалить субъект «{subj['name']}»?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                )
                if ans == QMessageBox.StandardButton.Yes:
                    try:
                        del_fn(subj["id"])
                        self._refresh()
                    except Exception as exc:
                        QMessageBox.critical(self, "Ошибка", f"Не удалось удалить субъект:\n{exc}")
            else:
                QMessageBox.information(
                    self,
                    "Информация",
                    "В модуле db.py пока нет функции delete_subject.",
                )

    def _open_add(self):
        if not is_admin(self.current_user):
            return
        if AddSubjectDialog(self).exec() == QDialog.DialogCode.Accepted:
            self._refresh()


# =====================================================================
# 7. АГЕНТЫ (ТОЛЬКО АДМИНИСТРАТОР)
# =====================================================================
class RegisterAgentDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Регистрация агента")
        self.resize(500, 400)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 22, 40, 22)
        layout.setSpacing(8)

        title = QLabel("Регистрация агента")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 19px; font-weight: 600; margin-bottom: 4px;")

        fio_lbl = QLabel("ФИО агента")
        fio_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        fio_lbl.setStyleSheet("color: #CBD5E1;")

        self.fio_input = QLineEdit()
        self.fio_input.setPlaceholderText("Введите Фамилию Имя Отчество")

        login_lbl = QLabel("Логин")
        login_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        login_lbl.setStyleSheet("color: #CBD5E1; margin-top: 4px;")

        self.login_input = QLineEdit()
        self.login_input.setPlaceholderText("Введите логин")

        pass_lbl = QLabel("Пароль")
        pass_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pass_lbl.setStyleSheet("color: #CBD5E1; margin-top: 4px;")

        self.pass1_input = QLineEdit()
        self.pass1_input.setPlaceholderText("Придумайте пароль")
        self.pass1_input.setEchoMode(QLineEdit.EchoMode.Password)

        self.pass2_input = QLineEdit()
        self.pass2_input.setPlaceholderText("Повторно введите пароль")
        self.pass2_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.pass2_input.returnPressed.connect(self._submit)

        btn_row = QHBoxLayout()
        btn_row.setContentsMargins(0, 8, 0, 0)
        reg_btn = QPushButton("Зарегистрироваться")
        reg_btn.setObjectName("PrimaryBtn")
        reg_btn.setMinimumHeight(38)
        reg_btn.setMinimumWidth(180)
        reg_btn.clicked.connect(self._submit)
        btn_row.addStretch()
        btn_row.addWidget(reg_btn)
        btn_row.addStretch()

        layout.addWidget(title)
        layout.addWidget(fio_lbl)
        layout.addWidget(self.fio_input)
        layout.addWidget(login_lbl)
        layout.addWidget(self.login_input)
        layout.addWidget(pass_lbl)
        layout.addWidget(self.pass1_input)
        layout.addWidget(self.pass2_input)
        layout.addLayout(btn_row)

    def _submit(self):
        fio = self.fio_input.text().strip()
        login = self.login_input.text().strip()
        p1 = self.pass1_input.text()
        p2 = self.pass2_input.text()

        if not fio or not login or not p1 or not p2:
            QMessageBox.warning(self, "Внимание", "Заполните все поля.")
            return
        if len(p1) < 4:
            QMessageBox.warning(self, "Внимание", "Пароль должен содержать минимум 4 символа.")
            return
        if p1 != p2:
            QMessageBox.warning(self, "Внимание", "Пароли не совпадают.")
            return

        try:
            register_agent(full_name=fio, login=login, password=p1)
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка регистрации", f"Не удалось зарегистрировать агента:\n{exc}")
            return

        QMessageBox.information(self, "Успешно", f"Агент «{fio}» зарегистрирован.")
        self.accept()


class AgentsDialog(QDialog):
    def __init__(self, current_user: dict, parent=None):
        super().__init__(parent)
        self.current_user = current_user
        self.setWindowTitle("Список агентов")
        self.resize(460, 380)
        self._init_ui()
        self._refresh()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 22)
        layout.setSpacing(12)

        top = QHBoxLayout()
        top.addStretch()
        title = QLabel("Список агентов")
        title.setStyleSheet("font-size: 19px; font-weight: 600;")
        top.addWidget(title)
        top.addStretch()

        plus_btn = QPushButton("+")
        plus_btn.setObjectName("IconBtn")
        plus_btn.setFixedSize(36, 36)
        plus_btn.clicked.connect(self._open_register)
        top.addWidget(plus_btn)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.list_layout.setSpacing(8)
        scroll.setWidget(self.list_container)

        layout.addLayout(top)
        layout.addWidget(scroll)

    def _refresh(self):
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        agents = get_agents()
        if not agents:
            empty = QLabel("Агенты пока не зарегистрированы")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setStyleSheet("color: #94A3B8;")
            self.list_layout.addWidget(empty)
            return

        for ag in agents:
            cell = QFrame()
            cell.setObjectName("ItemCard")
            cl = QVBoxLayout(cell)
            cl.setContentsMargins(14, 10, 14, 10)
            lbl = QLabel(f"<b>{ag['full_name']}</b> <span style='color:#94A3B8;'>(@{ag['login']})</span>")
            cl.addWidget(lbl)

            if is_admin(self.current_user):
                cell.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
                cell.customContextMenuRequested.connect(lambda pos, a=ag, w=cell: self._on_context_menu(w, pos, a))

            self.list_layout.addWidget(cell)

    def _on_context_menu(self, widget: QFrame, pos, ag: dict):
        if not is_admin(self.current_user):
            return
        menu = QMenu(self)
        del_act = menu.addAction("Удалить агента")
        chosen = menu.exec(widget.mapToGlobal(pos))
        if chosen == del_act:
            target_label = f"{ag['full_name']} (@{ag['login']})"
            if not confirm_admin_password(self, self.current_user, target_label):
                return
            try:
                delete_agent(ag["id"])
                self._refresh()
            except Exception as exc:
                QMessageBox.critical(self, "Ошибка", f"Не удалось удалить агента:\n{exc}")

    def _open_register(self):
        if not is_admin(self.current_user):
            return
        if RegisterAgentDialog(self).exec() == QDialog.DialogCode.Accepted:
            self._refresh()


# =====================================================================
# 8. СТАТУСЫ СДЕЛОК
# =====================================================================
class DealsStatusDialog(QDialog):
    DEAL_STATUSES = ["Новая заявка", "В работе", "Сделка завершена", "Отклонена"]

    def __init__(self, current_user: dict, parent=None):
        super().__init__(parent)
        self.current_user = current_user
        self._filter_by_dates = False
        self.setWindowTitle("Статусы сделок")
        self.resize(780, 520)
        self._init_ui()
        self._refresh_deals()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 18, 24, 22)
        layout.setSpacing(12)

        top = QHBoxLayout()
        back_btn = QPushButton("←")
        back_btn.setFixedSize(38, 36)
        back_btn.clicked.connect(self.accept)

        title_text = "Статусы сделок" if is_admin(self.current_user) else "Мои заявки"
        title = QLabel(title_text)
        title.setStyleSheet("font-size: 19px; font-weight: 600; margin-left: 6px;")

        dates_lbl = QLabel("Выбранные даты:")
        dates_lbl.setStyleSheet("color: #CBD5E1;")

        self.date_from = QDateEdit()
        self.date_from.setCalendarPopup(True)
        self.date_from.setDate(QDate.currentDate().addMonths(-1))

        self.date_to = QDateEdit()
        self.date_to.setCalendarPopup(True)
        self.date_to.setDate(QDate.currentDate())

        apply_btn = QPushButton("Показать")
        apply_btn.setObjectName("PrimaryBtn")
        apply_btn.clicked.connect(self._apply_dates)

        all_btn = QPushButton("Все даты")
        all_btn.clicked.connect(self._show_all_dates)

        top.addWidget(back_btn)
        top.addWidget(title)
        top.addStretch()
        top.addWidget(dates_lbl)
        top.addWidget(self.date_from)
        top.addWidget(self.date_to)
        top.addWidget(apply_btn)
        top.addWidget(all_btn)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.list_layout.setSpacing(10)
        scroll.setWidget(self.list_container)

        layout.addLayout(top)
        layout.addWidget(scroll)

    def _apply_dates(self):
        self._filter_by_dates = True
        self._refresh_deals()

    def _show_all_dates(self):
        self._filter_by_dates = False
        self._refresh_deals()

    def _refresh_deals(self):
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        d_from: Optional[date] = None
        d_to: Optional[date] = None
        if self._filter_by_dates:
            d_from = self.date_from.date().toPyDate()
            d_to = self.date_to.date().toPyDate()

        owner_filter = None if is_admin(self.current_user) else self.current_user["id"]

        try:
            deals = get_deals(date_from=d_from, date_to=d_to, user_id=owner_filter)
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка", f"Не удалось загрузить заявки:\n{exc}")
            return

        if not deals:
            empty_msg = (
                "Сделки за выбранный период отсутствуют"
                if is_admin(self.current_user)
                else "У вас пока нет оформленных заявок"
            )
            empty = QLabel(empty_msg)
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setStyleSheet("color: #94A3B8; padding: 24px;")
            self.list_layout.addWidget(empty)
            return

        for deal in deals:
            row_card = QFrame()
            row_card.setObjectName("DealCard")
            grid = QGridLayout(row_card)
            grid.setContentsMargins(14, 12, 14, 12)
            grid.setHorizontalSpacing(10)
            grid.setVerticalSpacing(10)

            f_deal = QLabel(f"<b>Номер сделки:</b> #{deal['id']}")
            f_user = QLabel(f"<b>Имя пользователя:</b> {deal['user_name']}")
            f_client = QLabel(f"<b>ФИО клиента:</b> {deal['client_name']}")
            for w in (f_deal, f_user, f_client):
                w.setObjectName("DealFieldBox")

            grid.addWidget(f_deal, 0, 0)
            grid.addWidget(f_user, 0, 1)
            grid.addWidget(f_client, 0, 2)

            status_box = QFrame()
            status_box.setObjectName("DealFieldBox")
            sb_layout = QHBoxLayout(status_box)
            sb_layout.setContentsMargins(0, 0, 0, 0)
            sb_layout.setSpacing(6)
            st_lbl = QLabel("<b>Статус сделки:</b>")
            st_lbl.setStyleSheet("background: transparent; border: none; padding: 0;")
            sb_layout.addWidget(st_lbl)

            status_combo = QComboBox()
            statuses = list(self.DEAL_STATUSES)
            if deal["status"] not in statuses:
                statuses.insert(0, deal["status"])
            status_combo.addItems(statuses)
            status_combo.setCurrentText(deal["status"])
            status_combo.currentTextChanged.connect(
                lambda new_st, did=deal["id"]: self._on_status_changed(did, new_st)
            )
            sb_layout.addWidget(status_combo)

            f_obj = QLabel(f"<b>Номер объекта:</b> #{deal['object_id']} ({deal['object_title']})")
            f_phone = QLabel(f"<b>Номер клиента:</b> {deal['client_phone']}")
            for w in (f_obj, f_phone):
                w.setObjectName("DealFieldBox")

            grid.addWidget(status_box, 1, 0)
            grid.addWidget(f_obj, 1, 1)
            grid.addWidget(f_phone, 1, 2)

            self.list_layout.addWidget(row_card)

    def _on_status_changed(self, deal_id: int, new_status: str):
        try:
            update_deal_status(deal_id, new_status)
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка", f"Не удалось обновить статус:\n{exc}")
            self._refresh_deals()


# =====================================================================
# 9. ГЛАВНОЕ МЕНЮ + БОКОВОЕ МЕНЮ ПО РОЛЯМ
# =====================================================================
class MainMenuWindow(QWidget):
    def __init__(self, current_user: dict, on_logout):
        super().__init__()
        self.current_user = current_user
        self.on_logout = on_logout
        self.objects_list = []

        self.search_text = ""
        self.selected_category_id: Optional[int] = None
        self.selected_subject_id: Optional[int] = None
        self.selected_status = "Все"

        self.setWindowTitle("Агентство недвижимости")
        self.resize(960, 620)
        self._init_ui()
        self._refresh_objects()

    def _init_ui(self):
        main_v = QVBoxLayout(self)
        main_v.setContentsMargins(0, 0, 0, 0)
        main_v.setSpacing(0)

        header = QFrame()
        header.setStyleSheet("background-color: #232931; border-bottom: 1px solid #38414E;")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(16, 10, 20, 10)

        self.burger_btn = QPushButton("☰")
        self.burger_btn.setObjectName("IconBtn")
        self.burger_btn.setFixedSize(40, 36)
        self.burger_btn.clicked.connect(self._toggle_drawer)

        brand_lbl = QLabel("Агентство недвижимости")
        brand_lbl.setStyleSheet("font-size: 16px; font-weight: 600; background: transparent;")

        user_lbl = QLabel(f"{self.current_user['login']} ({self.current_user['role']})")
        user_lbl.setStyleSheet("color: #CBD5E1; background: transparent;")

        logout_btn = QPushButton("Выйти")
        logout_btn.clicked.connect(self._handle_logout)

        header_layout.addWidget(self.burger_btn)
        header_layout.addSpacing(8)
        header_layout.addWidget(brand_lbl)
        header_layout.addStretch()
        header_layout.addWidget(user_lbl)
        header_layout.addSpacing(12)
        header_layout.addWidget(logout_btn)

        main_v.addWidget(header)

        body_row = QHBoxLayout()
        body_row.setContentsMargins(0, 0, 0, 0)
        body_row.setSpacing(0)

        self.drawer = QFrame()
        self.drawer.setObjectName("SideDrawer")
        self.drawer.setFixedWidth(245)
        self.drawer.setVisible(False)

        drawer_layout = QVBoxLayout(self.drawer)
        drawer_layout.setContentsMargins(16, 18, 16, 18)
        drawer_layout.setSpacing(10)

        btn_subjects = QPushButton("Субъекты недвижимости")
        btn_subjects.setObjectName("NavBtn")
        btn_subjects.clicked.connect(self._open_subjects)

        btn_objects = QPushButton("Объекты недвижимости")
        btn_objects.setObjectName("NavBtn")
        btn_objects.clicked.connect(self._reset_and_refresh)

        btn_categories = QPushButton("Категории")
        btn_categories.setObjectName("NavBtn")
        btn_categories.clicked.connect(self._open_categories)

        drawer_layout.addWidget(btn_subjects)
        drawer_layout.addWidget(btn_objects)
        drawer_layout.addWidget(btn_categories)

        if is_admin(self.current_user):
            btn_agents = QPushButton("Агенты")
            btn_agents.setObjectName("NavBtn")
            btn_agents.clicked.connect(self._open_agents)
            drawer_layout.addWidget(btn_agents)

        deals_label = "Сделки" if is_admin(self.current_user) else "Мои заявки"
        btn_deals = QPushButton(deals_label)
        btn_deals.setObjectName("NavBtn")
        btn_deals.clicked.connect(self._open_deals)
        drawer_layout.addWidget(btn_deals)
        drawer_layout.addStretch()

        body_row.addWidget(self.drawer)

        content_wrap = QWidget()
        content_layout = QHBoxLayout(content_wrap)
        content_layout.setContentsMargins(20, 18, 16, 18)
        content_layout.setSpacing(14)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)

        self.grid_host = QWidget()
        self.cards_grid = QGridLayout(self.grid_host)
        self.cards_grid.setSpacing(16)
        self.cards_grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.scroll.setWidget(self.grid_host)

        actions_col = QVBoxLayout()
        actions_col.setSpacing(10)
        actions_col.setContentsMargins(0, 6, 0, 0)

        self.add_obj_btn = QPushButton("+")
        self.add_obj_btn.setObjectName("IconBtn")
        self.add_obj_btn.setToolTip("Загрузить объект недвижимости")
        self.add_obj_btn.setFixedSize(40, 40)
        self.add_obj_btn.clicked.connect(self._open_load_object)
        self.add_obj_btn.setVisible(is_admin(self.current_user))

        self.filter_btn = QPushButton()
        self.filter_btn.setObjectName("IconBtn")
        self.filter_btn.setIcon(make_filter_icon(20, "#F1F5F9"))
        self.filter_btn.setToolTip("Фильтрация объектов")
        self.filter_btn.setFixedSize(40, 40)
        self.filter_btn.clicked.connect(self._open_filter_dialog)

        actions_col.addWidget(self.add_obj_btn)
        actions_col.addWidget(self.filter_btn)
        actions_col.addStretch()

        content_layout.addWidget(self.scroll, stretch=1)
        content_layout.addLayout(actions_col)

        body_row.addWidget(content_wrap, stretch=1)
        main_v.addLayout(body_row)

    def _toggle_drawer(self):
        self.drawer.setVisible(not self.drawer.isVisible())

    def _reset_and_refresh(self):
        self.search_text = ""
        self.selected_category_id = None
        self.selected_subject_id = None
        self.selected_status = "Все"
        self.drawer.setVisible(False)
        self._refresh_objects()

    def _refresh_objects(self):
        while self.cards_grid.count():
            item = self.cards_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        try:
            items = get_objects(
                search_text=self.search_text,
                category_id=self.selected_category_id,
                subject_id=self.selected_subject_id,
                status=self.selected_status,
            )
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка", f"Не удалось загрузить объекты:\n{exc}")
            return

        self.objects_list = items
        if not items:
            empty_lbl = QLabel("Объекты недвижимости не найдены")
            empty_lbl.setStyleSheet("font-size: 14px; color: #94A3B8;")
            self.cards_grid.addWidget(empty_lbl, 0, 0)
            return

        cols = 3
        for idx, obj in enumerate(items):
            row = idx // cols
            col = idx % cols
            card = self._make_object_card(obj)
            self.cards_grid.addWidget(card, row, col)

    def _make_object_card(self, obj: dict) -> QFrame:
        card = QFrame()
        card.setObjectName("ItemCard")
        card.setFixedSize(200, 165)
        card.setCursor(Qt.CursorShape.PointingHandCursor)
        card.mousePressEvent = lambda event, data=obj: self._on_card_click(event, data)

        if is_admin(self.current_user):
            card.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            card.customContextMenuRequested.connect(lambda pos, data=obj, w=card: self._on_object_context_menu(w, pos, data))

        layout = QVBoxLayout(card)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(6)

        thumb = QLabel()
        thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        thumb.setFixedHeight(76)
        thumb.setStyleSheet("background-color: #1E242B; border-radius: 8px; color: #94A3B8; font-size: 12px;")
        set_pixmap_into_label(thumb, obj.get("photo_png"), "Нет фото")

        title = QLabel(obj["title"])
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setWordWrap(True)
        title.setMaximumHeight(34)
        title.setStyleSheet("font-weight: 600; font-size: 12px; background: transparent;")

        bottom = QHBoxLayout()
        bottom.setContentsMargins(0, 0, 0, 0)
        price_lbl = QLabel(format_price(obj["price"]))
        price_lbl.setStyleSheet("font-size: 11px; font-weight: 600; color: #93C5FD; background: transparent;")

        badge_lbl = QLabel(obj["status"])
        badge_lbl.setStyleSheet(status_badge_style(obj["status"]) + " font-size: 10px;")

        bottom.addWidget(price_lbl)
        bottom.addStretch()
        bottom.addWidget(badge_lbl)

        layout.addWidget(thumb)
        layout.addWidget(title)
        layout.addLayout(bottom)
        return card

    def _on_object_context_menu(self, widget: QFrame, pos, obj_data: dict):
        if not is_admin(self.current_user):
            return
        menu = QMenu(self)
        edit_act = menu.addAction("Изменить объект")
        del_act = menu.addAction("Удалить объект")
        chosen = menu.exec(widget.mapToGlobal(pos))
        if chosen == edit_act:
            if LoadObjectDialog(self, edit_data=obj_data).exec() == QDialog.DialogCode.Accepted:
                self._refresh_objects()
        elif chosen == del_act:
            del_fn = getattr(db_module, "delete_object", None)
            if callable(del_fn):
                ans = QMessageBox.question(
                    self,
                    "Удаление объекта",
                    f"Удалить объект «{obj_data['title']}»?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                )
                if ans == QMessageBox.StandardButton.Yes:
                    try:
                        del_fn(obj_data["id"])
                        self._refresh_objects()
                    except Exception as exc:
                        QMessageBox.critical(self, "Ошибка", f"Не удалось удалить объект:\n{exc}")
            else:
                QMessageBox.information(
                    self,
                    "Информация",
                    "В модуле db.py пока нет функции delete_object.",
                )

    def _on_card_click(self, event, data: dict):
        if event.button() == Qt.MouseButton.LeftButton:
            self._open_object_card(data)

    def _find_updated_object(self, object_id: int, fallback: dict) -> dict:
        try:
            fresh = get_objects()
            for item in fresh:
                if item["id"] == object_id:
                    return item
        except Exception:
            pass
        return fallback

    def _open_object_card(self, obj_data: dict):
        current_obj = obj_data
        while True:
            dlg = ObjectCardDialog(current_obj, self.current_user, self)
            dlg.exec()
            if not dlg.open_offer_requested:
                break

            offer_dlg = OfferDialog(current_obj, self.current_user, self)
            offer_dlg.exec()
            if offer_dlg.deal_created:
                self._refresh_objects()
                current_obj = self._find_updated_object(current_obj["id"], current_obj)

    def _open_load_object(self):
        if not is_admin(self.current_user):
            QMessageBox.warning(self, "Доступ запрещён", "Добавлять объекты может только администратор.")
            return
        dlg = LoadObjectDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._refresh_objects()

    def _open_filter_dialog(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Фильтр объектов недвижимости")
        dlg.resize(400, 260)
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(10)

        search_box = QLineEdit(self.search_text)
        search_box.setPlaceholderText("Поиск по названию или описанию")

        cat_box = QComboBox()
        cat_box.addItem("Все категории", None)
        for c in get_categories():
            cat_box.addItem(c["name"], c["id"])
        cat_idx = cat_box.findData(self.selected_category_id)
        if cat_idx >= 0:
            cat_box.setCurrentIndex(cat_idx)

        subj_box = QComboBox()
        subj_box.addItem("Все субъекты", None)
        for s in get_subjects():
            subj_box.addItem(s["name"], s["id"])
        subj_idx = subj_box.findData(self.selected_subject_id)
        if subj_idx >= 0:
            subj_box.setCurrentIndex(subj_idx)

        status_box = QComboBox()
        status_box.addItems(["Все", "Доступен", "В сделке", "Продано", "Сдан"])
        status_box.setCurrentText(self.selected_status)

        btns = QHBoxLayout()
        apply_btn = QPushButton("Применить")
        apply_btn.setObjectName("PrimaryBtn")
        clear_btn = QPushButton("Сбросить")
        btns.addWidget(clear_btn)
        btns.addWidget(apply_btn)

        def on_apply():
            self.search_text = search_box.text().strip()
            self.selected_category_id = cat_box.currentData()
            self.selected_subject_id = subj_box.currentData()
            self.selected_status = status_box.currentText()
            dlg.accept()
            self._refresh_objects()

        def on_clear():
            self.search_text = ""
            self.selected_category_id = None
            self.selected_subject_id = None
            self.selected_status = "Все"
            dlg.accept()
            self._refresh_objects()

        apply_btn.clicked.connect(on_apply)
        clear_btn.clicked.connect(on_clear)

        lay.addWidget(search_box)
        lay.addWidget(cat_box)
        lay.addWidget(subj_box)
        lay.addWidget(status_box)
        lay.addStretch()
        lay.addLayout(btns)
        dlg.exec()

    def _open_categories(self):
        self.drawer.setVisible(False)
        CategoriesDialog(self.current_user, self).exec()

    def _open_subjects(self):
        self.drawer.setVisible(False)
        SubjectsDialog(self.current_user, self).exec()

    def _open_agents(self):
        if not is_admin(self.current_user):
            return
        self.drawer.setVisible(False)
        AgentsDialog(self.current_user, self).exec()

    def _open_deals(self):
        self.drawer.setVisible(False)
        DealsStatusDialog(self.current_user, self).exec()
        self._refresh_objects()

    def _handle_logout(self):
        clear_remembered_user(self.current_user["id"])
        self.close()
        self.on_logout()


def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(APP_STYLESHEET)
    window = LoginWindow(auto_login=True)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()