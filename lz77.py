import struct
from typing import List, Tuple, Optional
import logging

class LZ77Compressor:
    """
    Упрощенная и надежная реализация алгоритма LZ77.
    Использует более простой формат кодирования.
    """
    
    def __init__(self, window_size: int = 4096, lookahead_size: int = 18):
        """
        Инициализация компрессора LZ77.
        
        Args:
            window_size: Размер словаря (буфера поиска) в байтах (макс 32767)
            lookahead_size: Размер буфера предпросмотра в байтах (макс 127)
        """
        self.window_size = min(window_size, 32767)  # Ограничиваем для 15-битного кодирования
        self.lookahead_size = min(lookahead_size, 127)  # Ограничиваем для 7-битного кодирования
        self.min_match_length = 3
        
    def find_longest_match(self, data: bytes, current_pos: int) -> Tuple[int, int]:
        """
        Поиск самого длинного совпадения в словаре.
        
        Returns:
            (смещение, длина) лучшего совпадения
        """
        if current_pos == 0 or current_pos >= len(data):
            return 0, 0
            
        # Определяем границы поиска
        search_start = max(0, current_pos - self.window_size)
        search_end = current_pos
        max_match_len = min(self.lookahead_size, len(data) - current_pos)
        
        if max_match_len < self.min_match_length:
            return 0, 0
        
        best_match_distance = 0
        best_match_length = 0
        
        # Простой линейный поиск
        for match_start in range(search_start, search_end):
            # Проверяем совпадение
            match_len = 0
            while (match_len < max_match_len and 
                   match_start + match_len < search_end and
                   data[match_start + match_len] == data[current_pos + match_len]):
                match_len += 1
            
            if match_len >= self.min_match_length and match_len > best_match_length:
                best_match_length = match_len
                best_match_distance = current_pos - match_start
                # Если нашли максимально возможную длину, выходим
                if best_match_length == max_match_len:
                    break
        
        return best_match_distance, best_match_length
    
    def compress(self, data: bytes) -> bytes:
        """
        Сжатие данных алгоритмом LZ77.
        
        Returns:
            Сжатые данные в виде байтовой строки
        """
        if not data:
            return b''
        
        compressed = bytearray()
        i = 0
        data_len = len(data)
        
        logging.info(f"LZ77: Начало сжатия данных размером {data_len} байт")
        
        while i < data_len:
            distance, length = self.find_longest_match(data, i)
            
            if length >= self.min_match_length:
                # Кодируем совпадение
                # Формат: [1LLLLLLL] [DDDDDDDD] [DDDDDDDD]
                # где L - длина (7 бит), D - расстояние (16 бит)
                token_header = 0x80 | min(length, 127)  # Старший бит=1, длина в младших 7 битах
                compressed.append(token_header)
                
                # Расстояние кодируем 2 байтами
                distance_bytes = struct.pack('<H', min(distance, 65535))
                compressed.extend(distance_bytes)
                
                # Пропускаем matched байты
                i += length
                
                # logging.debug(f"LZ77: [{i-length}] Совпадение: смещение={distance}, длина={length}")
            else:
                # Кодируем одиночный символ
                char = data[i]
                
                # Формат: [0xxxxxxx] (старший бит=0)
                # Для символов со старшим битом=1 используем специальную последовательность
                if char & 0x80:
                    # Кодируем как: [0x80] [символ без старшего бита]
                    compressed.append(0x80)
                    compressed.append(char & 0x7F)
                else:
                    compressed.append(char)
                
                i += 1
        
        compression_ratio = len(compressed) / data_len if data_len > 0 else 1.0
        logging.info(f"LZ77: Сжатие завершено. Размер: {data_len} → {len(compressed)} байт ({compression_ratio:.2%})")
        
        return bytes(compressed)
    
    def decompress(self, compressed_data: bytes) -> bytes:
        """
        Распаковка данных, сжатых алгоритмом LZ77.
        
        Returns:
            Восстановленные данные
        """
        if not compressed_data:
            return b''
        
        decompressed = bytearray()
        i = 0
        data_len = len(compressed_data)
        
        logging.info(f"LZ77: Начало распаковки данных размером {data_len} байт")
        
        while i < data_len:
            byte = compressed_data[i]
            i += 1
            
            if byte == 0x80:  # Специальная последовательность для символов со старшим битом
                if i >= data_len:
                    break
                # Восстанавливаем символ со старшим битом
                char = compressed_data[i] | 0x80
                decompressed.append(char)
                i += 1
                
            elif byte & 0x80:  # LZ77 токен (старший бит = 1)
                if i + 1 >= data_len:  # Нужно как минимум 2 байта для расстояния
                    break
                
                length = byte & 0x7F  # Длина совпадения
                
                # Читаем расстояние (2 байта)
                if i + 1 >= data_len:
                    break
                distance = struct.unpack('<H', compressed_data[i:i+2])[0]
                i += 2
                
                # Проверяем корректность данных
                if distance == 0 or length == 0:
                    continue
                
                if distance > len(decompressed):
                    # Некорректное расстояние - добавляем нули
                    for _ in range(length):
                        decompressed.append(0)
                else:
                    # Копируем совпадение
                    start_pos = len(decompressed) - distance
                    for j in range(length):
                        if start_pos + j >= len(decompressed):
                            # За пределами буфера - копируем последний байт
                            decompressed.append(decompressed[-1] if decompressed else 0)
                        else:
                            decompressed.append(decompressed[start_pos + j])
                
                # logging.debug(f"LZ77: Восстановление: смещение={distance}, длина={length}")
                    
            else:  # Обычный символ (старший бит = 0)
                decompressed.append(byte)
        
        logging.info(f"LZ77: Распаковка завершена. Восстановлено {len(decompressed)} байт")
        return bytes(decompressed)


class ImprovedLZ77Compressor(LZ77Compressor):
    """
    Улучшенная версия LZ77 с оптимизациями для текста.
    """
    
    def __init__(self):
        super().__init__(window_size=8192, lookahead_size=64)
        self.min_match_length = 3
    
    def analyze_data(self, data: bytes) -> dict:
        """
        Простой анализ данных.
        """
        if not data:
            return {'size': 0, 'is_text': False, 'entropy': 0}
        
        # Определяем, похоже ли на текст (много ASCII или UTF-8)
        text_chars = sum(1 for b in data[:1000] if 32 <= b <= 126 or b in (9, 10, 13))
        is_text = text_chars / min(1000, len(data)) > 0.7
        
        return {
            'size': len(data),
            'is_text': is_text,
            'text_ratio': text_chars / min(1000, len(data))
        }
    
    def smart_compress(self, data: bytes) -> Tuple[bytes, dict]:
        """
        Умное сжатие с адаптацией параметров.
        """
        analysis = self.analyze_data(data)
        
        # Адаптация параметров
        if analysis['is_text']:
            # Для текста увеличиваем окно поиска
            self.window_size = 16384
            self.min_match_length = 4  # Для текста ищем более длинные совпадения
        else:
            # Для бинарных данных
            self.window_size = 4096
            self.min_match_length = 3
        
        logging.info(f"LZ77 адаптивный: анализ - {analysis}")
        logging.info(f"LZ77 адаптивный: параметры - окно={self.window_size}, мин.совпадение={self.min_match_length}")
        
        compressed = self.compress(data)
        
        stats = {
            'original_size': len(data),
            'compressed_size': len(compressed),
            'compression_ratio': len(compressed) / len(data) if len(data) > 0 else 0,
            'analysis': analysis
        }
        
        return compressed, stats


def lz77_compress_file(input_path: str, output_path: str) -> dict:
    """
    Сжатие файла алгоритмом LZ77.
    """
    try:
        with open(input_path, 'rb') as f:
            data = f.read()
        
        compressor = ImprovedLZ77Compressor()
        compressed_data, stats = compressor.smart_compress(data)
        
        # Сохранение сжатых данных
        with open(output_path, 'wb') as f:
            f.write(b'LZ77')
            f.write(struct.pack('>I', len(data)))
            f.write(compressed_data)
        
        print(f"LZ77: Файл {input_path} сжат в {output_path}")
        print(f"LZ77: Коэффициент: {stats['compression_ratio']:.2%}")
        
        return stats
        
    except Exception as e:
        print(f"LZ77: Ошибка сжатия: {e}")
        raise


def lz77_decompress_file(input_path: str, output_path: str) -> bool:
    """
    Распаковка файла, сжатого алгоритмом LZ77.
    """
    try:
        with open(input_path, 'rb') as f:
            magic = f.read(4)
            if magic != b'LZ77':
                print(f"LZ77: Некорректный формат файла")
                return False
            
            original_size = struct.unpack('>I', f.read(4))[0]
            compressed_data = f.read()
        
        compressor = LZ77Compressor()
        decompressed_data = compressor.decompress(compressed_data)
        
        with open(output_path, 'wb') as f:
            f.write(decompressed_data)
        
        print(f"LZ77: Файл распакован в {output_path}")
        return True
        
    except Exception as e:
        print(f"LZ77: Ошибка распаковки: {e}")
        return False


# Тестирование
if __name__ == '__main__':
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == 'test':
        print("\n" + "="*60)
        print("ТЕСТИРОВАНИЕ АЛГОРИТМА LZ77 (УПРОЩЕННАЯ ВЕРСИЯ)")
        print("="*60)
        
        # Тест 1: Простой текст
        print("\nТест 1: Простой текст с повторениями")
        test_data = b"Hello, World! Hello, World! Hello, World! " * 5
        print(f"Размер: {len(test_data)} байт")
        
        compressor = LZ77Compressor()
        compressed = compressor.compress(test_data)
        decompressed = compressor.decompress(compressed)
        
        success = test_data == decompressed
        print(f"Сжато: {len(compressed)} байт ({len(compressed)/len(test_data):.2%})")
        print(f"Правильно: {success}")
        
        # Тест 2: Русский текст (маленький)
        print("\nТест 2: Русский текст (маленький)")
        russian_small = "Привет мир! " * 10
        test_data_ru = russian_small.encode('utf-8')
        print(f"Размер: {len(test_data_ru)} байт")
        print(f"Символов: {len(russian_small)}")
        
        compressed_ru = compressor.compress(test_data_ru)
        decompressed_ru = compressor.decompress(compressed_ru)
        
        success_ru = test_data_ru == decompressed_ru
        print(f"Сжато: {len(compressed_ru)} байт ({len(compressed_ru)/len(test_data_ru):.2%})")
        print(f"Правильно: {success_ru}")
        
        if not success_ru:
            # Детальный анализ
            print("\nДетальный анализ расхождений:")
            min_len = min(len(test_data_ru), len(decompressed_ru))
            differences = []
            for i in range(min_len):
                if test_data_ru[i] != decompressed_ru[i]:
                    differences.append((i, test_data_ru[i], decompressed_ru[i]))
                    if len(differences) > 5:
                        break
            
            for pos, orig, dec in differences[:5]:
                print(f"  Позиция {pos}: оригинал={orig:02x}({chr(orig) if 32 <= orig < 127 else '?'}) != "
                      f"декодир={dec:02x}({chr(dec) if 32 <= dec < 127 else '?'})")
        
        # Тест 3: Высокая избыточность
        print("\nТест 3: Высокая избыточность")
        test_repeat = b"A" * 100 + b"B" * 50 + b"C" * 25
        print(f"Размер: {len(test_repeat)} байт")
        
        compressed_rep = compressor.compress(test_repeat)
        decompressed_rep = compressor.decompress(compressed_rep)
        
        print(f"Сжато: {len(compressed_rep)} байт ({len(compressed_rep)/len(test_repeat):.2%})")
        print(f"Правильно: {test_repeat == decompressed_rep}")
        
        # Тест 4: Улучшенная версия
        print("\nТест 4: Улучшенный LZ77")
        imp_compressor = ImprovedLZ77Compressor()
        
        # Тестируем на английском
        imp_compressed, stats = imp_compressor.smart_compress(test_data)
        imp_decompressed = imp_compressor.decompress(imp_compressed)
        
        print(f"Анализ: {stats['analysis']}")
        print(f"Размер: {len(test_data)} → {len(imp_compressed)} байт ({stats['compression_ratio']:.2%})")
        print(f"Правильно: {test_data == imp_decompressed}")
        
        # Тестируем на русском
        imp_compressed_ru, stats_ru = imp_compressor.smart_compress(test_data_ru)
        imp_decompressed_ru = imp_compressor.decompress(imp_compressed_ru)
        
        print(f"\nРусский текст анализ: {stats_ru['analysis']}")
        print(f"Русский размер: {len(test_data_ru)} → {len(imp_compressed_ru)} байт ({stats_ru['compression_ratio']:.2%})")
        print(f"Правильно: {test_data_ru == imp_decompressed_ru}")
        
        print("\n" + "="*60)
        print("ТЕСТИРОВАНИЕ ЗАВЕРШЕНО")
        print("="*60)
        
        # Дополнительная проверка
        if not (test_data_ru == imp_decompressed_ru):
            print("\nПОИСК ПРИЧИНЫ ОШИБКИ:")
            print(f"Оригинал (первые 50 байт): {test_data_ru[:50].hex()}")
            print(f"Сжатые (первые 50 байт): {imp_compressed_ru[:50].hex()}")
            print(f"Восстановлено (первые 50 байт): {imp_decompressed_ru[:50].hex()}")
            
            # Построчное сравнение
            print("\nПострочное сравнение первых 20 байт:")
            for i in range(min(20, len(test_data_ru), len(imp_decompressed_ru))):
                orig = test_data_ru[i]
                dec = imp_decompressed_ru[i]
                match = "✓" if orig == dec else "✗"
                print(f"{i:3d}: {orig:02x} {dec:02x} {match}")