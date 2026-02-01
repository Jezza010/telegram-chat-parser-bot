import logging
from typing import List, Dict, Any, Set
from datetime import datetime
from collections import defaultdict

from parsers import JSONParser, HTMLParser
from utils import get_file_extension, validate_file_format
from config import SUPPORTED_FORMATS

logger = logging.getLogger(__name__)


class ParticipantExtractor:
    def __init__(self):
        self.participants: Dict[str, Dict[str, Any]] = {}
        self.mentions: Set[str] = set()
        self.channels: Set[str] = set()
        self.message_counts: Dict[str, int] = defaultdict(int)
        self.first_seen: Dict[str, datetime] = {}
        self.last_seen: Dict[str, datetime] = {}

    def process_files(self, file_paths: List[str]) -> bool:
        success_count = 0

        for file_path in file_paths:
            if not validate_file_format(file_path, SUPPORTED_FORMATS):
                logger.warning(f"Unsupported file format: {file_path}")
                continue

            ext = get_file_extension(file_path)

            if ext == '.json':
                parser = JSONParser()
            elif ext == '.html':
                parser = HTMLParser()
            else:
                continue

            if parser.parse_file(file_path):
                self._extract_from_parser(parser)
                success_count += 1

        logger.info(f"Processed {success_count} out of {len(file_paths)} files")
        return success_count > 0

    def _extract_from_parser(self, parser):
        participants = parser.extract_participants()

        for participant in participants:
            user_id = participant.get('id', '')

            if self._is_deleted_account(participant):
                continue

            if not user_id or user_id == '0':
                continue

            if user_id in self.participants:
                existing = self.participants[user_id]
                for key, value in participant.items():
                    if value and (not existing.get(key) or existing.get(key) == ''):
                        existing[key] = value
            else:
                self.participants[user_id] = participant

        mentions = parser.extract_mentions()
        self.mentions.update(mentions)

        messages = parser.get_messages()
        for msg in messages:
            user_id = self._get_user_id_from_message(msg)
            if user_id and user_id in self.participants:
                self.message_counts[user_id] += 1

                msg_date = self._extract_message_date(msg)
                if msg_date:
                    if user_id not in self.first_seen or msg_date < self.first_seen[user_id]:
                        self.first_seen[user_id] = msg_date
                    if user_id not in self.last_seen or msg_date > self.last_seen[user_id]:
                        self.last_seen[user_id] = msg_date

    def _is_deleted_account(self, participant: Dict[str, Any]) -> bool:
        # name_ — запасной ID из HTML-парсера, когда нет числового id
        username = participant.get('username', '').lower()
        first_name = participant.get('first_name', '').lower()

        deleted_indicators = [
            'deleted account',
            'удалённый аккаунт',
            'deleted',
            'удален',
            'account deleted',
        ]

        for indicator in deleted_indicators:
            if indicator in username or indicator in first_name:
                return True

        user_id = participant.get('id', '')
        if not user_id or user_id == '0' or user_id.startswith('name_'):
            if not first_name or first_name in deleted_indicators:
                return True

        return False

    def _get_user_id_from_message(self, msg: Dict[str, Any]) -> str:
        if 'from_id' in msg:
            user_id = msg['from_id']
            if isinstance(user_id, dict) and 'user_id' in user_id:
                return str(user_id['user_id'])
            return str(user_id)
        elif 'from' in msg:
            from_data = msg['from']
            if isinstance(from_data, dict) and 'id' in from_data:
                return str(from_data['id'])
        return ''

    def _extract_message_date(self, msg: Dict[str, Any]) -> datetime:
        try:
            if 'date' in msg:
                date_str = msg['date']
                if isinstance(date_str, str):
                    for fmt in ['%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M:%S', '%d.%m.%Y %H:%M:%S']:
                        try:
                            return datetime.strptime(date_str.split('.')[0], fmt)
                        except ValueError:
                            continue
                elif isinstance(date_str, (int, float)):
                    return datetime.fromtimestamp(date_str)
        except Exception as e:
            logger.debug(f"Could not parse date from message: {e}")

        return datetime.now()

    def get_participants(self) -> List[Dict[str, Any]]:
        result = []

        for user_id, participant in self.participants.items():
            participant_data = {
                'id': user_id,
                'username': participant.get('username', ''),
                'first_name': participant.get('first_name', ''),
                'last_name': participant.get('last_name', ''),
                'bio': participant.get('bio', ''),
                'message_count': self.message_counts.get(user_id, 0),
                'first_seen': self.first_seen.get(user_id, datetime.now()).strftime('%Y-%m-%d %H:%M:%S'),
                'last_seen': self.last_seen.get(user_id, datetime.now()).strftime('%Y-%m-%d %H:%M:%S'),
            }
            result.append(participant_data)

        result.sort(key=lambda x: (x.get('username', '') or x.get('first_name', '')).lower())

        return result

    def get_mentions(self) -> List[str]:
        return sorted(list(self.mentions))

    def get_channels(self) -> List[str]:
        return sorted(list(self.channels))

    def get_participant_count(self) -> int:
        return len(self.participants)
