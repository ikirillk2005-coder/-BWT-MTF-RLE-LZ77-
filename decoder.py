import argparse
import logging
import os
import json
import struct
from pathlib import Path
from typing import List
import sys

# Импорт LZ77 декомпрессора
try:
    from lz77 import LZ77Compressor
except ImportError:
    print("Внимание: LZ77 модуль не найден. Поддержка LZ77 архивов ограничена.")
    LZ77Compressor = None

# Существующие функции BWT+MTF+RLE
def reverse_burrows_wheeler_transform(transformed_data: bytes, original_index: int) -> bytes:
    """Обратное преобразование Барроуза-Уилера"""
    if not transformed_data:
        return b''

    n = len(transformed_data)
    if original_index < 0 or original_index >= n:
        raise ValueError(f"Некорректный индекс: {original_index}")

    # Создаем и сортируем пары (символ, индекс)
    pairs = [(transformed_data[i], i) for i in range(n)]
    pairs.sort(key=lambda x: x[0])

    # Восстанавливаем оригинальную строку
    result = bytearray(n)
    next_index = original_index
    for i in range(n):
        next_index = pairs[next_index][1]
        result[i] = transformed_data[next_index]

    return bytes(result)


def reverse_move_to_front_transform(encoded_indices: List[int]) -> bytes:
    """Обратное Move-to-Front преобразование"""
    if not encoded_indices:
        return b''

    alphabet = list(range(256))
    result = bytearray()

    for idx in encoded_indices:
        if idx < 0 or idx >= len(alphabet):
            raise ValueError(f"Некорректный индекс MTF: {idx}")
        
        char = alphabet[idx]
        result.append(char)
        
        if idx != 0:
            alphabet.pop(idx)
            alphabet.insert(0, char)

    return bytes(result)


def decode_run_length_encoding(compressed_data: bytes) -> List[int]:
    """RLE декодирование"""
    if not compressed_data:
        return []

    decoded_values = []
    position = 0
    data_length = len(compressed_data)

    while position < data_length:
        header = compressed_data[position]
        position += 1

        if header & 0x80:  # RLE-последовательность
            run_length = header & 0x7F
            if position >= data_length:
                raise ValueError("Неожиданный конец данных")
            
            value = compressed_data[position]
            position += 1
            decoded_values.extend([value] * run_length)
        else:  # Сырые данные
            raw_length = header
            if position + raw_length > data_length:
                raise ValueError(f"Неожиданный конец данных")
            
            raw_data = compressed_data[position:position + raw_length]
            decoded_values.extend(raw_data)
            position += raw_length

    return decoded_values

class MultiAlgorithmDecoder:
    """Декодер для архивов с поддержкой BWT+MTF+RLE и LZ77"""
    
    def __init__(self):
        self.lz77_decompressor = LZ77Compressor() if LZ77Compressor else None
    
    def decompress_bwt_data(self, compressed_data: bytes) -> bytes:
        """Декомпрессия BWT+MTF+RLE данных"""
        if len(compressed_data) < 4:
            raise ValueError("Слишком короткие данные для BWT")
        
        # Первые 4 байта - индекс BWT
        bwt_index = int.from_bytes(compressed_data[:4], 'big')
        
        # Остальные данные - RLE сжатые MTF индексы
        rle_data = compressed_data[4:]
        
        # Декомпрессия
        mtf_indices = decode_run_length_encoding(rle_data)
        bwt_data = reverse_move_to_front_transform(mtf_indices)
        original_data = reverse_burrows_wheeler_transform(bwt_data, bwt_index)
        
        return original_data
    
    def decompress_lz77_data(self, compressed_data: bytes) -> bytes:
        """Декомпрессия LZ77 данных"""
        if not self.lz77_decompressor:
            raise ValueError("LZ77 декомпрессор не доступен")
        
        return self.lz77_decompressor.decompress(compressed_data)
    
    def extract_archive(self, archive_path: str, output_dir: str) -> bool:
        """Извлечение архива - ИСПРАВЛЕННАЯ ВЕРСИЯ"""
        try:
            with open(archive_path, 'rb') as f:
                # Чтение заголовка
                magic = f.read(4)
                if magic != b'BWT2' and magic != b'BWT1':
                    logging.error(f"Некорректный формат архива: {magic}")
                    return False
                
                header_len = int.from_bytes(f.read(4), 'big')
                header_json = f.read(header_len).decode('utf-8')
                header = json.loads(header_json)
                
                logging.info(f"Версия архива: {header.get('version', 1)}")
                logging.info(f"Алгоритм: {header.get('algorithm', 'unknown')}")
                logging.info(f"Файлов: {header.get('file_count', 0)}")
                
                # Считываем ВСЕ сжатые данные
                compressed_data = f.read()
                data_start_pos = f.tell() - len(compressed_data)
                
                logging.debug(f"Данные начинаются с позиции: {data_start_pos}")
                logging.debug(f"Размер данных: {len(compressed_data)} байт")
                
                # Создание выходной директории
                os.makedirs(output_dir, exist_ok=True)
                
                # Получаем метаданные сжатия
                compression_metadata = header.get('compression_metadata', [])
                
                # Сортируем файлы: сначала директории
                files_info = header['files']
                sorted_files = sorted(files_info, key=lambda x: (x['is_dir'], x['path']))
                
                # Сначала создаем все директории
                for file_info in sorted_files:
                    if file_info['is_dir']:
                        dir_path = os.path.join(output_dir, file_info['path'])
                        os.makedirs(dir_path, exist_ok=True)
                        
                        if 'mode' in file_info:
                            try:
                                os.chmod(dir_path, file_info['mode'])
                            except:
                                pass
                        
                        if 'mtime' in file_info:
                            try:
                                os.utime(dir_path, (file_info['mtime'], file_info['mtime']))
                            except:
                                pass
                        
                        logging.debug(f"Создана директория: {dir_path}")
                
                # Затем обрабатываем файлы
                for file_info in sorted_files:
                    if not file_info['is_dir']:
                        file_path = os.path.join(output_dir, file_info['path'])
                        
                        # Получаем индекс метаданных
                        metadata_idx = file_info.get('metadata_index', -1)
                        
                        # Проверяем, есть ли метаданные для этого файла
                        if 0 <= metadata_idx < len(compression_metadata):
                            meta = compression_metadata[metadata_idx]
                            
                            # Получаем смещение и размер сжатых данных
                            offset = meta.get('offset', 0)
                            compressed_size = meta.get('compressed_size', 0)
                            algorithm = meta.get('algorithm', 'bwt')
                            
                            logging.debug(f"Обработка файла {file_info['path']}: "
                                         f"смещение={offset}, размер={compressed_size}, алгоритм={algorithm}")
                            
                            # Проверяем границы данных
                            if offset >= len(compressed_data):
                                logging.error(f"Смещение {offset} вне диапазона данных "
                                             f"(макс: {len(compressed_data)}) для файла {file_info['path']}")
                                continue
                            
                            # Определяем конец данных
                            end_offset = offset + compressed_size
                            if compressed_size == 0:
                                # Если размер не указан, читаем до конца
                                end_offset = len(compressed_data)
                            
                            end_offset = min(end_offset, len(compressed_data))
                            
                            # Извлекаем сжатые данные
                            chunk = compressed_data[offset:end_offset]
                            
                            # Декомпрессия в зависимости от алгоритма
                            file_data = None
                            try:
                                if algorithm == 'none':
                                    # Несжатые данные
                                    file_data = chunk
                                
                                elif algorithm == 'lz77':
                                    # LZ77 данные
                                    if self.lz77_decompressor:
                                        file_data = self.decompress_lz77_data(chunk)
                                    else:
                                        logging.warning(f"LZ77 декомпрессор не доступен, "
                                                       f"используем сырые данные для {file_info['path']}")
                                        file_data = chunk
                                
                                elif algorithm == 'bwt':
                                    # BWT+MTF+RLE данные
                                    file_data = self.decompress_bwt_data(chunk)
                                
                                else:
                                    # Неизвестный алгоритм
                                    logging.warning(f"Неизвестный алгоритм {algorithm}, "
                                                   f"используем сырые данные для {file_info['path']}")
                                    file_data = chunk
                                
                            except Exception as e:
                                logging.error(f"Ошибка декомпрессии файла {file_info['path']} "
                                             f"(алгоритм: {algorithm}): {e}")
                                # В случае ошибки используем сырые данные
                                file_data = chunk
                            
                            # Создаем директорию для файла
                            os.makedirs(os.path.dirname(file_path), exist_ok=True)
                            
                            # Сохраняем файл
                            try:
                                with open(file_path, 'wb') as out_file:
                                    out_file.write(file_data)
                                
                                # Восстанавливаем атрибуты
                                if 'mode' in file_info:
                                    try:
                                        os.chmod(file_path, file_info['mode'])
                                    except:
                                        pass
                                
                                if 'mtime' in file_info:
                                    try:
                                        os.utime(file_path, (file_info['mtime'], file_info['mtime']))
                                    except:
                                        pass
                                
                                # Проверяем размер
                                expected_size = file_info.get('size', 0)
                                actual_size = len(file_data)
                                
                                if expected_size > 0 and actual_size != expected_size:
                                    logging.warning(f"Размер файла {file_info['path']} не совпадает: "
                                                  f"ожидалось {expected_size}, получено {actual_size}")
                                
                                logging.info(f"Восстановлен файл: {file_path} "
                                           f"({actual_size} байт, алгоритм: {algorithm})")
                                
                            except Exception as e:
                                logging.error(f"Ошибка сохранения файла {file_path}: {e}")
                        
                        else:
                            # Нет метаданных для файла
                            logging.error(f"Нет метаданных для файла {file_info['path']} "
                                         f"(индекс: {metadata_idx})")
                
                logging.info(f"Архив успешно извлечен в: {output_dir}")
                return True
                
        except Exception as e:
            logging.error(f"Ошибка извлечения архива: {e}")
            import traceback
            logging.error(traceback.format_exc())
            return False


def main():
    parser = argparse.ArgumentParser(
        description='Декодер архивов с поддержкой BWT+MTF+RLE и LZ77',
        epilog='Примеры использования:\n'
               '  python decoder.py -i archive.bwr -o output_dir\n'
               '  python decoder.py -i archive.bwr -o output_dir -v\n',
        formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument('--input', '-i', required=True, help='Входной архив')
    parser.add_argument('--output', '-o', required=True, help='Выходная директория')
    parser.add_argument('--verbose', '-v', action='store_true', help='Подробный вывод')
    
    args = parser.parse_args()
    
    # Настройка логирования
    level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(level=level, format='[%(levelname)s] %(message)s')
    
    # Проверка входного файла
    if not os.path.exists(args.input):
        logging.error(f"Архив не найден: {args.input}")
        return 1
    
    # Извлечение архива
    decoder = MultiAlgorithmDecoder()
    if decoder.extract_archive(args.input, args.output):
        print(f"\nАрхив успешно извлечен в: {args.output}")
        return 0
    else:
        print(f"\nОшибка при извлечении архива")
        return 1


if __name__ == '__main__':
    sys.exit(main())