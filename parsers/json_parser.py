import json
import logging
import re
from typing import List, Dict, Any, Optional
from pathlib import Path

logger = logging.getLogger(__name__)


class JSONParser:
    def __init__(self):
        self.messages: List[Dict[str, Any]] = []
        self.users: Dict[str, Dict[str, Any]] = {}

    def parse_file(self, file_path: str) -> bool:
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            if 'messages' in data:
                messages = data['messages']
            elif 'chats' in data and isinstance(data['chats'], list):
                messages = []
                for chat in data['chats']:
                    if 'messages' in chat:
                        messages.extend(chat['messages'])
            else:
                messages = data if isinstance(data, list) else []

            if 'users' in data:
                for user in data['users']:
                    if 'id' in user:
                        user_id = str(user['id'])
                        self.users[user_id] = user

            for msg in messages:
                if isinstance(msg, dict):
                    self.messages.append(msg)

            logger.info(f"Parsed {len(self.messages)} messages from {file_path}")
            return True

        except json.JSONDecodeError as e:
            logger.error(f"JSON decode error in {file_path}: {e}")
            return False
        except Exception as e:
            logger.error(f"Error parsing JSON file {file_path}: {e}")
            return False

    def get_messages(self) -> List[Dict[str, Any]]:
        return self.messages

    def get_user_info(self, user_id: str) -> Optional[Dict[str, Any]]:
        return self.users.get(str(user_id))

    def extract_participants(self) -> List[Dict[str, Any]]:
        participants = {}

        for msg in self.messages:
            user = None
            if 'from_id' in msg:
                user_id = msg['from_id']
                if isinstance(user_id, dict) and 'user_id' in user_id:
                    user_id = str(user_id['user_id'])
                else:
                    user_id = str(user_id)

                if user_id in self.users:
                    user = self.users[user_id]
                elif 'from' in msg:
                    user = msg['from']
                    if 'id' in user:
                        self.users[str(user['id'])] = user
            elif 'from' in msg:
                user = msg['from']
                if isinstance(user, dict) and 'id' in user:
                    user_id = str(user['id'])
                    self.users[user_id] = user

            if user and isinstance(user, dict):
                user_id = str(user.get('id', ''))

                if not user_id or user_id == '0':
                    continue

                if user_id in participants:
                    continue

                participant = {
                    'id': user_id,
                    'username': user.get('username') or user.get('name') or '',
                    'first_name': user.get('first_name') or user.get('name') or '',
                    'last_name': user.get('last_name') or '',
                    'bio': user.get('bio') or user.get('about') or '',
                }

                if not participant['username'] and 'username' in user:
                    participant['username'] = user['username']

                participants[user_id] = participant

        return list(participants.values())

    def extract_mentions(self) -> List[str]:
        mentions = set()

        for msg in self.messages:
            text = msg.get('text', '')
            if isinstance(text, str):
                pattern = r'@(\w+)'
                found_mentions = re.findall(pattern, text)
                mentions.update(found_mentions)
            elif isinstance(text, list):
                for item in text:
                    if isinstance(item, dict) and item.get('type') == 'mention':
                        mention = item.get('text', '').lstrip('@')
                        if mention:
                            mentions.add(mention)

        return sorted(list(mentions))
