import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def test_imports():
    missing_deps = []
    try:
        import config
        print("[OK] config.py импортирован")
    except Exception as e:
        print(f"[ОШИБКА] config.py: {e}")
        return False

    try:
        import utils
        print("[OK] utils.py импортирован")
    except Exception as e:
        print(f"[ОШИБКА] utils.py: {e}")
        return False

    try:
        from parsers import JSONParser, HTMLParser
        print("[OK] parsers импортированы")
    except ImportError as e:
        if 'bs4' in str(e) or 'lxml' in str(e):
            missing_deps.append("beautifulsoup4 или lxml")
            print("[ВНИМАНИЕ] parsers: нет зависимостей (pip install beautifulsoup4 lxml)")
        else:
            print(f"[ОШИБКА] parsers: {e}")
            return False
    except Exception as e:
        print(f"[ОШИБКА] parsers: {e}")
        return False

    try:
        import participant_extractor
        print("[OK] participant_extractor.py импортирован")
    except ImportError as e:
        if 'bs4' in str(e) or 'parsers' in str(e):
            print("[ВНИМАНИЕ] participant_extractor: нет зависимостей (pip install -r requirements.txt)")
        else:
            print(f"[ОШИБКА] participant_extractor.py: {e}")
            return False
    except Exception as e:
        print(f"[ОШИБКА] participant_extractor.py: {e}")
        return False

    try:
        import excel_generator
        print("[OK] excel_generator.py импортирован")
    except ImportError as e:
        if 'openpyxl' in str(e):
            missing_deps.append("openpyxl")
            print("[ВНИМАНИЕ] excel_generator: нет зависимости (pip install openpyxl)")
        else:
            print(f"[ОШИБКА] excel_generator.py: {e}")
            return False
    except Exception as e:
        print(f"[ОШИБКА] excel_generator.py: {e}")
        return False

    if missing_deps:
        print(f"\n[ИНФО] Не установлены: {', '.join(missing_deps)}")
        print("[ИНФО] Установите: pip install -r requirements.txt")
        print("[OK] Структура кода верна (нужно установить зависимости)")
    else:
        print("[OK] Все основные модули импортированы")

    return True


def test_basic_functionality():
    try:
        from utils import validate_file_format, get_file_extension
        from config import SUPPORTED_FORMATS, MAX_FILES_PER_USER

        assert MAX_FILES_PER_USER == 10
        assert len(SUPPORTED_FORMATS) > 0
        print("[OK] Конфигурация в порядке")

        assert validate_file_format("test.json", SUPPORTED_FORMATS) == True
        assert validate_file_format("test.html", SUPPORTED_FORMATS) == True
        assert validate_file_format("test.txt", SUPPORTED_FORMATS) == False
        print("[OK] Проверка формата файла работает")

        assert get_file_extension("test.json") == ".json"
        assert get_file_extension("test.HTML") == ".html"
        print("[OK] Извлечение расширения работает")

        try:
            from parsers import JSONParser, HTMLParser
            json_parser = JSONParser()
            html_parser = HTMLParser()
            assert json_parser is not None
            assert html_parser is not None
            print("[OK] Парсеры создаются")
        except (ImportError, NameError):
            print("[ПРОПУСК] Парсеры — зависимости не установлены")

        try:
            from participant_extractor import ParticipantExtractor
            extractor = ParticipantExtractor()
            assert extractor is not None
            print("[OK] Извлекатель участников создаётся")
        except (ImportError, NameError):
            print("[ПРОПУСК] Извлекатель — зависимости не установлены")

        try:
            from excel_generator import ExcelGenerator
            generator = ExcelGenerator()
            assert generator is not None
            print("[OK] Генератор Excel создаётся")
        except (ImportError, NameError):
            print("[ПРОПУСК] Генератор Excel — зависимости не установлены")

        print("\n[OK] Базовые проверки пройдены.")
        return True

    except AssertionError as e:
        print(f"[ОШИБКА] Проверка не прошла: {e}")
        return False
    except Exception as e:
        print(f"[ОШИБКА] Ошибка в тесте: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    print("Проверка структуры проекта...\n")

    imports_ok = test_imports()
    print()

    if imports_ok:
        functionality_ok = test_basic_functionality()

        if imports_ok and functionality_ok:
            print("\n[УСПЕХ] Все проверки пройдены. Структура бота в порядке.")
            sys.exit(0)
        else:
            print("\n[СБОЙ] Часть проверок не прошла.")
            sys.exit(1)
    else:
        print("\n[СБОЙ] Ошибки при импорте.")
        sys.exit(1)
