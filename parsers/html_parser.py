import logging
from typing import List, Dict, Any, Optional
from bs4 import BeautifulSoup
import re

logger = logging.getLogger(__name__)


class HTMLParser:
    def __init__(self):
        self.messages: List[Dict[str, Any]] = []
        self.users: Dict[str, Dict[str, Any]] = {}

    def parse_file(self, file_path: str) -> bool:
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()

            soup = BeautifulSoup(content, 'lxml')

            message_divs = soup.find_all('div', class_='message')

            for msg_div in message_divs:
                msg_data = self._parse_message_div(msg_div)
                if msg_data:
                    self.messages.append(msg_data)

            logger.info(f"Parsed {len(self.messages)} messages from {file_path}")
            return True

        except Exception as e:
            logger.error(f"Error parsing HTML file {file_path}: {e}")
            return False

    def _parse_message_div(self, msg_div) -> Optional[Dict[str, Any]]:
        try:
            msg_data = {}

            date_elem = msg_div.find('div', class_='date')
            if date_elem:
                msg_data['date'] = date_elem.get_text(strip=True)

            from_elem = msg_div.find('div', class_='from_name')
            if from_elem:
                from_text = from_elem.get_text(strip=True)
                msg_data['from_name'] = from_text

                from_link = from_elem.find('a')
                if from_link:
                    href = from_link.get('href', '')
                    user_id_match = re.search(r'user(\d+)', href)
                    if user_id_match:
                        user_id = user_id_match.group(1)
                        msg_data['from_id'] = user_id

                        if user_id not in self.users:
                            username = from_link.get_text(strip=True)
                            self.users[user_id] = {
                                'id': user_id,
                                'name': username,
                                'first_name': username.split()[0] if username else '',
                                'last_name': ' '.join(username.split()[1:]) if len(username.split()) > 1 else '',
                            }

            text_elem = msg_div.find('div', class_='text')
            if text_elem:
                msg_data['text'] = text_elem.get_text(separator=' ', strip=True)

                mentions = []
                for link in text_elem.find_all('a'):
                    href = link.get('href', '')
                    if 'tg://resolve?domain=' in href:
                        mention = href.split('domain=')[1].split('&')[0]
                        mentions.append(mention)
                if mentions:
                    msg_data['mentions'] = mentions

            return msg_data if msg_data else None

        except Exception as e:
            logger.error(f"Error parsing message div: {e}")
            return None

    def get_messages(self) -> List[Dict[str, Any]]:
        return self.messages

    def get_user_info(self, user_id: str) -> Optional[Dict[str, Any]]:
        return self.users.get(str(user_id))

    def extract_participants(self) -> List[Dict[str, Any]]:
        participants = {}

        for msg in self.messages:
            user_id = msg.get('from_id')
            from_name = msg.get('from_name', '')

            if not user_id:
                user_id = f"name_{hash(from_name)}"

            user_id = str(user_id)

            if not from_name or from_name.lower() in ['deleted account', 'удалённый аккаунт', '']:
                continue

            if user_id in participants:
                continue

            user = self.users.get(user_id, {})

            participant = {
                'id': user_id,
                'username': user.get('username') or from_name.split()[0] if from_name else '',
                'first_name': user.get('first_name') or from_name.split()[0] if from_name else '',
                'last_name': user.get('last_name') or (' '.join(from_name.split()[1:]) if len(from_name.split()) > 1 else ''),
                'bio': user.get('bio') or user.get('about') or '',
            }

            participants[user_id] = participant

        return list(participants.values())

    def extract_mentions(self) -> List[str]:
        mentions = set()

        for msg in self.messages:
            if 'mentions' in msg:
                mentions.update(msg['mentions'])

            text = msg.get('text', '')
            if isinstance(text, str):
                pattern = r'@(\w+)'
                found_mentions = re.findall(pattern, text)
                mentions.update(found_mentions)

        return sorted(list(mentions))
