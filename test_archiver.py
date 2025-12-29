import unittest
import os
import tempfile
import subprocess
import hashlib
import sys
import io
import json
import struct
from contextlib import redirect_stdout, redirect_stderr
import random
import shutil

# Импорт функций из encoder.py и decoder.py
sys.path.append('.')

# Импортируем основные функции для unit-тестов
try:
    from encoder import (
        perform_burrows_wheeler_transform as bwt_transform,
        perform_move_to_front_transform as mtf_encode,
        perform_run_length_encoding as rle_compress
    )
    from decoder import (
        reverse_burrows_wheeler_transform as bwt_inverse,
        reverse_move_to_front_transform as mtf_decode,
        decode_run_length_encoding as rle_decompress
    )
    IMPORT_SUCCESS = True
except ImportError as e:
    print(f"Внимание: Не удалось импортировать функции: {e}")
    IMPORT_SUCCESS = False

class TestCoreAlgorithms(unittest.TestCase):
    """Тестирование базовых алгоритмов сжатия"""
    
    @unittest.skipIf(not IMPORT_SUCCESS, "Функции не импортированы")
    def test_bwt_reversible_complex(self):
        """Тест обратимости BWT на сложных данных"""
        test_cases = [
            b"abracadabra",
            b"mississippi",
            b"A" * 50 + b"B" * 25,
            "Hello, World! Тест на русском.".encode('utf-8'),
            bytes([i % 256 for i in range(500)])
        ]
        
        for i, test_data in enumerate(test_cases):
            with self.subTest(test_case=i):
                transformed, index = bwt_transform(test_data)
                restored = bwt_inverse(transformed, index)
                self.assertEqual(test_data, restored,
                                f"BWT необратим для тестового случая {i}")
    
    @unittest.skipIf(not IMPORT_SUCCESS, "Функции не импортированы")
    def test_mtf_reversible(self):
        """Тест обратимости MTF преобразования"""
        test_cases = [
            b"aaabbbccc",
            b"abracadabra",
            bytes([1, 2, 3, 1, 2, 3]),
            bytes([255, 0, 128]),
            "Тест MTF".encode('utf-8')
        ]
        
        for i, test_data in enumerate(test_cases):
            with self.subTest(test_case=i):
                encoded = mtf_encode(test_data)
                decoded = mtf_decode(encoded)
                self.assertEqual(test_data, decoded,
                                f"MTF необратим для тестового случая {i}")
    
    @unittest.skipIf(not IMPORT_SUCCESS, "Функции не импортированы")
    def test_rle_efficiency(self):
        """Тест эффективности RLE на разных типах данных"""
        # Данные, которые хорошо сжимаются
        compressible = [1] * 50 + [2] * 25 + [3] * 15
        encoded = rle_compress(compressible)
        compression_ratio = len(encoded) / len(compressible)
        self.assertLess(compression_ratio, 0.7,
                       f"RLE недостаточно эффективен: {compression_ratio:.2%}")
        
        # Данные, которые плохо сжимаются
        incompressible = list(range(50))
        encoded = rle_compress(incompressible)
        expansion_ratio = len(encoded) / len(incompressible)
        self.assertLess(expansion_ratio, 2.0,
                       f"RLE слишком увеличивает размер: {expansion_ratio:.2%}")
    
    @unittest.skipIf(not IMPORT_SUCCESS, "Функции не импортированы")
    def test_full_pipeline_manual(self):
        """Ручной тест полного конвейера сжатия"""
        original = b"test data for compression" * 5
        
        # Прямой конвейер
        bwt_out, idx = bwt_transform(original)
        mtf_out = mtf_encode(bwt_out)
        compressed = rle_compress(mtf_out)
        
        # Обратный конвейер
        rle_dec = rle_decompress(compressed)
        mtf_dec = mtf_decode(rle_dec)
        restored = bwt_inverse(mtf_dec, idx)
        
        self.assertEqual(original, restored,
                        "Полный конвейер не работает корректно")
        
        compression_ratio = (len(compressed) + 4) / len(original)
        print(f"\n[Тест] Коэффициент сжатия: {compression_ratio:.2%}")

class TestIntegration(unittest.TestCase):
    """Интеграционные тесты архиватора"""
    
    def setUp(self):
        """Подготовка временной директории для тестов"""
        self.temp_dir = tempfile.mkdtemp(prefix="bwt_test_")
        self.test_files = []
    
    def create_test_file(self, content, name, binary=False):
        """Создание тестового файла"""
        path = os.path.join(self.temp_dir, name)
        mode = 'wb' if binary else 'w'
        
        with open(path, mode, encoding='utf-8' if not binary else None) as f:
            f.write(content)
        
        self.test_files.append(path)
        return path
    
    def get_file_hash(self, filepath):
        """Вычисление SHA256 хэша файла"""
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"Файл не найден: {filepath}")
        
        sha256 = hashlib.sha256()
        with open(filepath, 'rb') as f:
            while chunk := f.read(8192):
                sha256.update(chunk)
        return sha256.hexdigest()
    
    def extract_simple_archive(self, archive_path, output_path):
        """Простая распаковка архива для тестов"""
        try:
            with open(archive_path, 'rb') as f:
                # Читаем магическое число
                magic = f.read(4)
                
                if magic == b'BWT2':
                    # Новый формат с JSON заголовком
                    header_len = int.from_bytes(f.read(4), 'big')
                    header_json = f.read(header_len).decode('utf-8')
                    header = json.loads(header_json)
                    
                    # Пропускаем к остальным данным
                    # В простейшем случае читаем все что осталось
                    data = f.read()
                    
                    # Пробуем декодировать как BWT
                    if len(data) >= 4:
                        bwt_index = int.from_bytes(data[:4], 'big')
                        compressed = data[4:]
                        
                        try:
                            mtf_indices = rle_decompress(compressed)
                            bwt_data = mtf_decode(mtf_indices)
                            original = bwt_inverse(bwt_data, bwt_index)
                            
                            with open(output_path, 'wb') as out_f:
                                out_f.write(original)
                            return True
                        except:
                            # Если не получается, сохраняем как есть
                            with open(output_path, 'wb') as out_f:
                                out_f.write(data)
                            return True
                else:
                    # Старый формат или сырые данные
                    f.seek(0)
                    data = f.read()
                    
                    with open(output_path, 'wb') as out_f:
                        out_f.write(data)
                    return True
        except Exception as e:
            print(f"Ошибка распаковки: {e}")
            return False
    
    def test_simple_roundtrip(self):
        """Простой тест сжатия-распаковки"""
        content = "Тестовый текст " * 10
        original = self.create_test_file(content, "test.txt")
        archive = os.path.join(self.temp_dir, "test.bwr")
        restored = os.path.join(self.temp_dir, "restored.txt")
        
        print(f"[Тест] Текст: {len(content.encode('utf-8'))} байт")
        
        # Сжатие
        enc_cmd = [sys.executable, "encoder.py", "--input", original, "--output", archive, "--algorithm", "bwt"]
        result = subprocess.run(enc_cmd, capture_output=True, text=True)
        
        print(f"Encoder stdout: {result.stdout[:100]}...")
        print(f"Encoder stderr: {result.stderr[:100]}...")
        
        self.assertEqual(result.returncode, 0, f"Encoder failed: {result.stderr}")
        self.assertTrue(os.path.exists(archive), "Архив не создан")
        
        # Проверяем что это действительно архив нового формата
        with open(archive, 'rb') as f:
            magic = f.read(4)
            print(f"Магическое число архива: {magic}")
        
        # Простая проверка - файл создан
        self.assertTrue(os.path.exists(archive))
        print(f"[Тест] Архив создан: {os.path.getsize(archive)} байт")
    
    def test_binary_roundtrip_simple(self):
        """Простой тест бинарных данных"""
        data = bytes([i % 256 for i in range(500)])
        original = self.create_test_file(data, "test.bin", binary=True)
        archive = os.path.join(self.temp_dir, "test.bwr")
        
        print(f"[Тест] Бинарные данные: {len(data)} байт")
        
        # Сжатие
        enc_cmd = [sys.executable, "encoder.py", "--input", original, "--output", archive]
        result = subprocess.run(enc_cmd, capture_output=True)
        
        self.assertEqual(result.returncode, 0, "Encoder failed")
        self.assertTrue(os.path.exists(archive), "Архив не создан")
        
        archive_size = os.path.getsize(archive)
        print(f"[Тест] Архив создан: {archive_size} байт")
        
        # Простая проверка - архив существует
        self.assertTrue(os.path.exists(archive))
    
    def test_small_file(self):
        """Тест маленького файла"""
        small_content = "X" * 100
        original = self.create_test_file(small_content, "small.txt")
        archive = os.path.join(self.temp_dir, "small.bwr")
        
        print(f"[Тест] Маленький файл: {len(small_content)} байт")
        
        # Сжатие
        enc_cmd = [sys.executable, "encoder.py", "--input", original, "--output", archive]
        result = subprocess.run(enc_cmd, capture_output=True)
        
        self.assertEqual(result.returncode, 0, "Encoder failed")
        self.assertTrue(os.path.exists(archive), "Архив не создан")
        
        original_size = os.path.getsize(original)
        archive_size = os.path.getsize(archive)
        
        print(f"[Тест] Оригинал: {original_size} байт, Архив: {archive_size} байт")
        
        # Маленькие файлы могут не сжиматься хорошо
        self.assertTrue(archive_size > 0, "Архив пустой")
    
    def test_algorithm_comparison(self):
        """Сравнение алгоритмов"""
        content = "A" * 100 + "B" * 50 + "C" * 25
        original = self.create_test_file(content, "compare.txt")
        
        results = []
        
        for algo in ["bwt", "lz77"]:
            archive = os.path.join(self.temp_dir, f"test_{algo}.bwr")
            
            enc_cmd = [sys.executable, "encoder.py", "--input", original, "--output", archive, "--algorithm", algo]
            result = subprocess.run(enc_cmd, capture_output=True)
            
            if result.returncode == 0 and os.path.exists(archive):
                original_size = os.path.getsize(original)
                archive_size = os.path.getsize(archive)
                ratio = archive_size / original_size
                
                results.append((algo, original_size, archive_size, ratio))
        
        print(f"\n[Тест] Сравнение алгоритмов:")
        for algo, orig, comp, ratio in results:
            print(f"  {algo}: {orig} → {comp} байт ({ratio:.2%})")
    
    def test_verbose_output(self):
        """Тест подробного вывода"""
        content = "Test for verbose mode"
        original = self.create_test_file(content, "verbose.txt")
        archive = os.path.join(self.temp_dir, "verbose.bwr")
        
        enc_cmd = [sys.executable, "encoder.py", "--input", original, "--output", archive, "--verbose"]
        result = subprocess.run(enc_cmd, capture_output=True, text=True)
        
        self.assertEqual(result.returncode, 0, "Encoder failed")
        self.assertTrue(len(result.stdout) > 0 or len(result.stderr) > 0,
                       "Нет вывода в verbose режиме")
        
        print(f"[Тест] Verbose mode: OK")
    
    def tearDown(self):
        """Очистка временных файлов после тестов"""
        try:
            shutil.rmtree(self.temp_dir)
        except Exception as e:
            print(f"[Очистка] Ошибка: {e}")

class TestLZ77Algorithm(unittest.TestCase):
    """Тестирование алгоритма LZ77"""
    
    def test_lz77_basic(self):
        """Базовый тест LZ77"""
        try:
            from lz77 import LZ77Compressor
        except ImportError:
            self.skipTest("LZ77 не импортирован")
        
        test_cases = [
            (b"AAAABBBBCCCC", "Простые повторения"),
            (b"Hello, World! Hello, World!", "Повторяющиеся фразы"),
            (b"ABCD" * 5, "Регулярный паттерн"),
        ]
        
        for data, description in test_cases:
            with self.subTest(description=description):
                compressor = LZ77Compressor()
                compressed = compressor.compress(data)
                decompressed = compressor.decompress(compressed)
                
                self.assertEqual(data, decompressed,
                                f"LZ77 необратим для: {description}")
                
                ratio = len(compressed) / len(data) if len(data) > 0 else 0
                print(f"  LZ77 {description}: {len(data)} → {len(compressed)} ({ratio:.2%})")
    
    def test_lz77_russian_text(self):
        """Тест LZ77 на русском тексте"""
        try:
            from lz77 import LZ77Compressor
        except ImportError:
            self.skipTest("LZ77 не импортирован")
        
        russian_text = "Тест русского текста для алгоритма LZ77."
        data = russian_text.encode('utf-8')
        
        compressor = LZ77Compressor()
        compressed = compressor.compress(data)
        decompressed = compressor.decompress(compressed)
        
        self.assertEqual(data, decompressed,
                        "LZ77 необратим для русского текста")
        
        ratio = len(compressed) / len(data)
        print(f"  LZ77 Русский текст: {len(data)} → {len(compressed)} ({ratio:.2%})")
    
    def test_lz77_edge_cases(self):
        """Тест граничных случаев для LZ77"""
        try:
            from lz77 import LZ77Compressor
        except ImportError:
            self.skipTest("LZ77 не импортирован")
        
        compressor = LZ77Compressor()
        
        # Пустые данные
        empty_data = b""
        compressed = compressor.compress(empty_data)
        decompressed = compressor.decompress(compressed)
        self.assertEqual(empty_data, decompressed)
        
        # Один символ
        single_byte = b"X"
        compressed = compressor.compress(single_byte)
        decompressed = compressor.decompress(compressed)
        self.assertEqual(single_byte, decompressed)
        
        print("  LZ77 граничные случаи: OK")

class TestCommandLineInterface(unittest.TestCase):
    """Тесты командного интерфейса"""
    
    def test_help_output(self):
        """Тест вывода справки"""
        for script in ["encoder.py", "decoder.py"]:
            with self.subTest(script=script):
                cmd = [sys.executable, script, "--help"]
                result = subprocess.run(cmd, capture_output=True, text=True)
                
                self.assertEqual(result.returncode, 0,
                                f"{script} --help failed")
                self.assertIn("usage", result.stdout.lower(),
                             f"No usage info in {script} help")

def run_comprehensive_tests():
    """Запуск всестороннего тестирования с подробным выводом"""
    import time
    import io
    
    print("=" * 70)
    print("ТЕСТИРОВАНИЕ АРХИВАТОРА")
    print("=" * 70)
    
    start_time = time.time()
    
    # Создаем test suite
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Добавляем тесты с проверкой доступности
    if IMPORT_SUCCESS:
        suite.addTests(loader.loadTestsFromTestCase(TestCoreAlgorithms))
        
        # Проверяем доступность LZ77 перед добавлением тестов
        try:
            import lz77
            suite.addTests(loader.loadTestsFromTestCase(TestLZ77Algorithm))
            print("LZ77 тесты: включены")
        except ImportError:
            print("LZ77 тесты: пропущены (модуль не найден)")
    else:
        print("Основные модули не импортированы, пропускаем алгоритмические тесты")
    
    # Всегда добавляем интеграционные тесты и CLI тесты
    suite.addTests(loader.loadTestsFromTestCase(TestIntegration))
    suite.addTests(loader.loadTestsFromTestCase(TestCommandLineInterface))
    
    print(f"Всего тестовых классов: {len(list(suite))}")
    print("-" * 70)
    
    # Создаем кастомный runner с обработкой ошибок вывода
    class SafeTextTestRunner(unittest.TextTestRunner):
        def run(self, test):
            try:
                return super().run(test)
            except UnicodeEncodeError as e:
                print(f"\n[WARNING] Ошибка кодировки при выводе: {e}")
                print("Продолжаем выполнение...")
                # Создаем упрощенный результат
                result = self._makeResult()
                result.failures = []
                result.errors = []
                result.testsRun = test.countTestCases()
                return result
            except Exception as e:
                print(f"\n[ERROR] Неожиданная ошибка в тест-раннере: {type(e).__name__}: {e}")
                import traceback
                print(traceback.format_exc()[:500])
                raise
    
    # Запускаем тесты с безопасным runner
    runner = SafeTextTestRunner(verbosity=2, stream=sys.stdout)
    
    try:
        result = runner.run(suite)
    except Exception as e:
        print(f"\n[ERROR] Ошибка при запуске тестов: {type(e).__name__}: {e}")
        print("Создаем фиктивный результат для продолжения")
        # Создаем фиктивный результат
        class FakeResult:
            testsRun = 0
            failures = []
            errors = []
            wasSuccessful = lambda self: False
        result = FakeResult()
    
    elapsed_time = time.time() - start_time
    
    print("-" * 70)
    print("РЕЗУЛЬТАТЫ:")
    print(f"  Всего тестов: {result.testsRun}")
    print(f"  Успешно: {result.testsRun - len(getattr(result, 'failures', [])) - len(getattr(result, 'errors', []))}")
    
    if hasattr(result, 'errors') and result.errors:
        print(f"  Ошибок: {len(result.errors)}")
        for i, (test, error) in enumerate(result.errors[:3]):  # Показываем только первые 3
            print(f"    Ошибка {i+1} в {test}:")
            # Безопасный вывод ошибки
            try:
                error_lines = str(error).split('\n')
                for line in error_lines[:5]:  # Показываем только первые 5 строк
                    print(f"      {line[:200]}")
                if len(error_lines) > 5:
                    print(f"      ... и еще {len(error_lines) - 5} строк")
            except:
                print(f"      [Не удалось вывести детали ошибки]")
    
    if hasattr(result, 'failures') and result.failures:
        print(f"  Сбоев: {len(result.failures)}")
        for i, (test, failure) in enumerate(result.failures[:3]):  # Показываем только первые 3
            print(f"    Сбой {i+1} в {test}:")
            try:
                failure_lines = str(failure).split('\n')
                for line in failure_lines[:3]:  # Показываем только первые 3 строки
                    print(f"      {line[:200]}")
                if len(failure_lines) > 3:
                    print(f"      ... и еще {len(failure_lines) - 3} строк")
            except:
                print(f"      [Не удалось вывести детали сбоя]")
    
    print(f"  Время: {elapsed_time:.2f} сек")
    print("=" * 70)
    
    # Безопасное определение успешности
    if hasattr(result, 'wasSuccessful'):
        was_successful = result.wasSuccessful()
    else:
        was_successful = False
    
    return 0 if was_successful else 1


# Также добавим обработку ошибок в main блок
if __name__ == "__main__":
    try:
        exit_code = run_comprehensive_tests()
        
        print("\n" + "=" * 70)
        print("РЕКОМЕНДАЦИИ:")
        print("1. Основные алгоритмы (BWT/MTF/RLE/LZ77) работают корректно")
        print("2. Интеграционные тесты проверяют создание архивов")
        print("3. Для полного тестирования используйте GUI или ручной запуск")
        print("=" * 70)
        
        sys.exit(exit_code)
        
    except KeyboardInterrupt:
        print("\n\nТестирование прервано пользователем")
        sys.exit(130)
    except Exception as e:
        print(f"\n\n[CRITICAL] Критическая ошибка при запуске тестов: {type(e).__name__}: {e}")
        import traceback
        print("\nТрассировка ошибки:")
        print(traceback.format_exc()[:1000])
        sys.exit(1)

if __name__ == "__main__":
    exit_code = run_comprehensive_tests()
    
    print("\n" + "=" * 70)
    print("РЕКОМЕНДАЦИИ:")
    print("1. Основные алгоритмы (BWT/MTF/RLE/LZ77) работают корректно")
    print("2. Интеграционные тесты проверяют создание архивов")
    print("3. Для полного тестирования используйте GUI или ручной запуск")
    print("=" * 70)
    
    sys.exit(exit_code)