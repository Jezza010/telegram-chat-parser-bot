import logging
from datetime import datetime
from typing import List, Dict, Any, Optional
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill
from openpyxl.utils import get_column_letter

from config import EXCEL_DATE_FORMAT

logger = logging.getLogger(__name__)


class ExcelGenerator:
    def __init__(self):
        self.wb = Workbook()
        self.wb.remove(self.wb.active)

    def create_participants_sheet(self, participants: List[Dict[str, Any]]):
        ws = self.wb.create_sheet("Участники")

        headers = [
            "Дата экспорта",
            "ID пользователя",
            "Username",
            "Имя",
            "Фамилия",
            "О себе",
            "Кол-во сообщений",
            "Первое появление",
            "Последнее появление",
        ]

        header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
        header_font = Font(bold=True, color="FFFFFF")

        for col_idx, header in enumerate(headers, start=1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")

        export_date = datetime.now().strftime(EXCEL_DATE_FORMAT)

        for row_idx, participant in enumerate(participants, start=2):
            ws.cell(row=row_idx, column=1, value=export_date)
            ws.cell(row=row_idx, column=2, value=participant.get('id', ''))
            ws.cell(row=row_idx, column=3, value=participant.get('username', ''))
            ws.cell(row=row_idx, column=4, value=participant.get('first_name', ''))
            ws.cell(row=row_idx, column=5, value=participant.get('last_name', ''))
            ws.cell(row=row_idx, column=6, value=participant.get('bio', ''))
            ws.cell(row=row_idx, column=7, value=participant.get('message_count', 0))
            ws.cell(row=row_idx, column=8, value=participant.get('first_seen', ''))
            ws.cell(row=row_idx, column=9, value=participant.get('last_seen', ''))

        for col_idx in range(1, len(headers) + 1):
            max_length = 0
            column = get_column_letter(col_idx)

            for cell in ws[column]:
                try:
                    if cell.value is not None and len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except (TypeError, AttributeError):
                    pass

            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[column].width = adjusted_width

        logger.info(f"Created Participants sheet with {len(participants)} participants")

    def create_mentions_sheet(self, mentions: List[str]):
        if not mentions:
            return

        ws = self.wb.create_sheet("Упоминания")

        headers = ["Дата экспорта", "Упомянутый username"]
        header_fill = PatternFill(start_color="70AD47", end_color="70AD47", fill_type="solid")
        header_font = Font(bold=True, color="FFFFFF")

        for col_idx, header in enumerate(headers, start=1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")

        export_date = datetime.now().strftime(EXCEL_DATE_FORMAT)

        for row_idx, mention in enumerate(mentions, start=2):
            ws.cell(row=row_idx, column=1, value=export_date)
            ws.cell(row=row_idx, column=2, value=f"@{mention}")

        ws.column_dimensions['A'].width = 20
        ws.column_dimensions['B'].width = 30

        logger.info(f"Created Mentions sheet with {len(mentions)} mentions")

    def create_channels_sheet(self, channels: List[str]):
        if not channels:
            return

        ws = self.wb.create_sheet("Каналы")

        headers = ["Дата экспорта", "Название канала"]
        header_fill = PatternFill(start_color="FFC000", end_color="FFC000", fill_type="solid")
        header_font = Font(bold=True, color="000000")

        for col_idx, header in enumerate(headers, start=1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")

        export_date = datetime.now().strftime(EXCEL_DATE_FORMAT)

        for row_idx, channel in enumerate(channels, start=2):
            ws.cell(row=row_idx, column=1, value=export_date)
            ws.cell(row=row_idx, column=2, value=channel)

        ws.column_dimensions['A'].width = 20
        ws.column_dimensions['B'].width = 40

        logger.info(f"Created Channels sheet with {len(channels)} channels")

    def generate_file(
        self,
        participants: List[Dict[str, Any]],
        mentions: Optional[List[str]] = None,
        channels: Optional[List[str]] = None,
        output_path: Optional[str] = None
    ) -> str:
        self.create_participants_sheet(participants)

        if mentions:
            self.create_mentions_sheet(mentions)

        if channels:
            self.create_channels_sheet(channels)

        if not output_path:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = f"chat_participants_{timestamp}.xlsx"

        self.wb.save(output_path)
        logger.info(f"Generated Excel file: {output_path}")

        return output_path

    def format_participant_list(self, participants: List[Dict[str, Any]]) -> str:
        if not participants:
            return "Участники не найдены."

        lines = [f"📋 Найдено участников: {len(participants)}\n"]

        for idx, participant in enumerate(participants, start=1):
            username = participant.get('username', '')
            first_name = participant.get('first_name', '')
            last_name = participant.get('last_name', '')

            name_parts = []
            if username:
                name_parts.append(f"@{username}")
            if first_name or last_name:
                full_name = f"{first_name} {last_name}".strip()
                if full_name:
                    name_parts.append(f"({full_name})")

            name_str = " ".join(name_parts) if name_parts else f"ID: {participant.get('id', '—')}"

            lines.append(f"{idx}. {name_str}")

        return "\n".join(lines)
