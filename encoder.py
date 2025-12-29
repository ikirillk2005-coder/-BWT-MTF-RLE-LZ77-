import argparse
import logging
import os
import json
import struct
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Tuple, Optional
import sys

# Импорт LZ77 алгоритма
try:
    from lz77 import ImprovedLZ77Compressor
except ImportError:
    print("Внимание: LZ77 модуль не найден. Используется только BWT+MTF+RLE.")
    ImprovedLZ77Compressor = None

# Существующие функции BWT+MTF+RLE
def perform_burrows_wheeler_transform(data: bytes) -> Tuple[bytes, int]:
    """Преобразование Барроуза-Уилера"""
    if not data:
        return b'', 0

    n = len(data)
    indices = list(range(n))

    # Создаем все вращения
    rotations = []
    for i in range(n):
        rotations.append(data[i:] + data[:i])
    
    # Сортируем вращения
    sorted_rotations = sorted((rot, i) for i, rot in enumerate(rotations))
    
    # Собираем результат
    result = bytearray()
    original_index = -1
    
    for i, (rot, idx) in enumerate(sorted_rotations):
        result.append(rot[-1])  # Последний символ вращения
        if idx == 0:
            original_index = i
    
    return bytes(result), original_index


def perform_move_to_front_transform(data: bytes) -> List[int]:
    """Move-to-Front кодирование"""
    alphabet = list(range(256))
    result = []

    for byte in data:
        idx = alphabet.index(byte)
        result.append(idx)
        alphabet.pop(idx)
        alphabet.insert(0, byte)

    return result


def perform_run_length_encoding(data: List[int]) -> bytes:
    """RLE кодирование"""
    if not data:
        return b''

    encoded = bytearray()
    i = 0
    n = len(data)

    while i < n:
        current = data[i]
        count = 1
        while i + count < n and data[i + count] == current and count < 127:
            count += 1

        if count > 2:
            encoded.append(0x80 | count)
            encoded.append(current)
            i += count
        else:
            run_length = 0
            raw_data = bytearray()
            while i + run_length < n and run_length < 127:
                if (i + run_length + 2 < n and
                        data[i + run_length] == data[i + run_length + 1] == data[i + run_length + 2]):
                    break
                raw_data.append(data[i + run_length])
                run_length += 1

            encoded.append(run_length)
            encoded.extend(raw_data)
            i += run_length

    return bytes(encoded)


class MultiAlgorithmArchiver:
    """Архиватор с поддержкой BWT+MTF+RLE и LZ77"""
    
    ALGORITHMS = {
        'bwt': 'BWT+MTF+RLE',
        'lz77': 'LZ77',
        'auto': 'Автоматический выбор'
    }
    
    def __init__(self, algorithm: str = 'auto'):
        self.algorithm = algorithm
        self.archive_version = 2
        self.magic_number = b'BWT2'
        
        # Инициализация компрессоров
        self.bwt_compressor = None
        self.lz77_compressor = ImprovedLZ77Compressor() if ImprovedLZ77Compressor else None
    
    def compress_with_bwt(self, data: bytes) -> Tuple[bytes, int]:
        """Сжатие BWT+MTF+RLE"""
        if not data:
            return b'', 0
        
        bwt_data, index = perform_burrows_wheeler_transform(data)
        mtf_data = perform_move_to_front_transform(bwt_data)
        compressed = perform_run_length_encoding(mtf_data)
        
        return compressed, index
    
    def compress_with_lz77(self, data: bytes) -> bytes:
        """Сжатие LZ77"""
        if not self.lz77_compressor:
            raise ValueError("LZ77 компрессор не доступен")
        
        compressed, stats = self.lz77_compressor.smart_compress(data)
        return compressed
    
    def analyze_data_for_algorithm(self, data: bytes) -> str:
        """Простой анализ для выбора алгоритма"""
        if len(data) < 100:
            return 'bwt'
        
        # Простая эвристика
        unique_bytes = len(set(data))
        repetition_ratio = unique_bytes / len(data)
        
        # Если много уникальных байтов, используем BWT
        if repetition_ratio > 0.5:
            return 'bwt'
        else:
            return 'lz77'
    
    def compress_data(self, data: bytes) -> Tuple[bytes, dict]:
        """Сжатие данных выбранным алгоритмом"""
        if len(data) == 0:
            return b'', {
                'algorithm': 'none',
                'original_size': 0,
                'compressed_size': 0,
                'ratio': 0
            }
        
        algorithm_to_use = self.algorithm
        
        if algorithm_to_use == 'auto':
            algorithm_to_use = self.analyze_data_for_algorithm(data)
        
        if algorithm_to_use == 'bwt':
            compressed, bwt_index = self.compress_with_bwt(data)
            metadata = {
                'algorithm': 'bwt',
                'original_size': len(data),
                'compressed_size': len(compressed) + 4,
                'bwt_index': bwt_index,
                'ratio': (len(compressed) + 4) / len(data) if len(data) > 0 else 0
            }
            result = bwt_index.to_bytes(4, 'big') + compressed
            return result, metadata
        
        elif algorithm_to_use == 'lz77':
            if not self.lz77_compressor:
                logging.warning("LZ77 не доступен, используем BWT")
                return self.compress_data(data)
            
            compressed = self.compress_with_lz77(data)
            metadata = {
                'algorithm': 'lz77',
                'original_size': len(data),
                'compressed_size': len(compressed),
                'ratio': len(compressed) / len(data) if len(data) > 0 else 0
            }
            return compressed, metadata
        
        else:
            raise ValueError(f"Неизвестный алгоритм: {algorithm_to_use}")
    
    def scan_directory(self, path: str) -> List[Dict]:
        """Сканирование директории для получения списка файлов"""
        file_list = []
        
        if os.path.isfile(path):
            # Одиночный файл
            stat = os.stat(path)
            file_list.append({
                'path': os.path.basename(path),
                'full_path': path,
                'size': stat.st_size,
                'mtime': stat.st_mtime,
                'mode': stat.st_mode,
                'is_dir': False
            })
        else:
            # Директория
            for root, dirs, files in os.walk(path):
                # Относительный путь от исходной директории
                rel_root = os.path.relpath(root, os.path.dirname(path) if os.path.dirname(path) else '.')
                
                # Добавляем директории
                for dir_name in dirs:
                    dir_path = os.path.join(root, dir_name)
                    stat = os.stat(dir_path)
                    file_list.append({
                        'path': os.path.join(rel_root, dir_name),
                        'full_path': dir_path,
                        'size': 0,
                        'mtime': stat.st_mtime,
                        'mode': stat.st_mode,
                        'is_dir': True
                    })
                
                # Добавляем файлы
                for file_name in files:
                    file_path = os.path.join(root, file_name)
                    stat = os.stat(file_path)
                    file_list.append({
                        'path': os.path.join(rel_root, file_name),
                        'full_path': file_path,
                        'size': stat.st_size,
                        'mtime': stat.st_mtime,
                        'mode': stat.st_mode,
                        'is_dir': False
                    })
        
        return file_list
    

    def create_archive(self, input_path: str, output_path: str) -> Dict:
        """Создание архива"""
        try:
            # Сканирование
            files = self.scan_directory(input_path)
            logging.info(f"Найдено {len(files)} файлов/папок для архивации")
            
            # Сортируем файлы: сначала директории, потом файлы
            files.sort(key=lambda x: (x['is_dir'], x['path']))
            
            # Два отдельных списка для корректной обработки
            file_metadata = []  # Метаданные сжатия (только для файлов)
            files_info = []     # Информация о файлах для заголовка
            
            # Обрабатываем каждый файл
            archive_data = bytearray()
            current_offset = 0
            
            # Сначала обрабатываем файлы (не директории)
            for file_info in files:
                if not file_info['is_dir']:
                    try:
                        # Чтение и сжатие файла
                        with open(file_info['full_path'], 'rb') as f:
                            data = f.read()
                        
                        compressed, meta = self.compress_data(data)
                        
                        # Сохраняем метаданные для этого файла
                        file_meta = {
                            'path': file_info['path'],
                            'is_dir': False,
                            'offset': current_offset,  # Текущее смещение
                            'compressed_size': len(compressed),  # Размер сжатых данных
                            'original_size': len(data),
                            'algorithm': meta.get('algorithm', 'bwt'),
                            'ratio': meta.get('ratio', 0)
                        }
                        
                        # Добавляем в общие метаданные
                        file_metadata.append(file_meta)
                        
                        # Добавляем информацию для заголовка
                        files_info.append({
                            'path': file_info['path'],
                            'size': file_info['size'],
                            'mtime': file_info['mtime'],
                            'mode': file_info['mode'],
                            'is_dir': False,
                            'metadata_index': len(file_metadata) - 1  # Индекс в file_metadata
                        })
                        
                        # Добавляем сжатые данные в архив
                        archive_data.extend(compressed)
                        current_offset += len(compressed)  # Важно: обновляем смещение!
                        
                        logging.info(
                            f"Файл {file_info['path']}: {len(data)} → {len(compressed)} байт "
                            f"({meta['algorithm']}, {meta['ratio']:.2%}), смещение: {file_meta['offset']}"
                        )
                        
                    except Exception as e:
                        logging.error(f"Ошибка обработки файла {file_info['path']}: {e}")
                        # Добавляем запись об ошибке
                        file_metadata.append({
                            'path': file_info['path'],
                            'is_dir': False,
                            'offset': current_offset,
                            'compressed_size': 0,
                            'original_size': file_info['size'],
                            'algorithm': 'none',
                            'ratio': 0
                        })
                        
                        files_info.append({
                            'path': file_info['path'],
                            'size': file_info['size'],
                            'mtime': file_info['mtime'],
                            'mode': file_info['mode'],
                            'is_dir': False,
                            'metadata_index': len(file_metadata) - 1
                        })
            
            # Теперь добавляем директории в заголовок (без данных в archive_data)
            for file_info in files:
                if file_info['is_dir']:
                    files_info.append({
                        'path': file_info['path'],
                        'size': 0,
                        'mtime': file_info['mtime'],
                        'mode': file_info['mode'],
                        'is_dir': True,
                        'metadata_index': -1  # У директорий нет метаданных сжатия
                    })
            
            # Создание заголовка
            header = {
                'version': self.archive_version,
                'algorithm': self.algorithm,
                'file_count': len(files_info),
                'created': datetime.now().isoformat(),
                'compression_metadata': file_metadata,  # Только файлы
                'files': files_info  # Все элементы (файлы и папки)
            }
            
            header_json = json.dumps(header, ensure_ascii=False, separators=(',', ':'))
            header_bytes = header_json.encode('utf-8')
            
            # Запись архива
            with open(output_path, 'wb') as f:
                # Магическое число + длина заголовка + заголовок
                f.write(self.magic_number)
                f.write(len(header_bytes).to_bytes(4, 'big'))
                f.write(header_bytes)
                
                # Данные файлов
                f.write(archive_data)
            
            # Статистика
            original_total = sum(f['size'] for f in files if not f['is_dir'])
            compressed_total = len(archive_data)
            total_size = len(header_bytes) + 8 + compressed_total
            overall_ratio = total_size / original_total if original_total > 0 else 0
            
            # Подсчет использования алгоритмов
            algo_stats = {}
            for meta in file_metadata:
                if not meta['is_dir']:
                    algo = meta['algorithm']
                    algo_stats[algo] = algo_stats.get(algo, 0) + 1
            
            stats = {
                'files_processed': len(files),
                'original_total': original_total,
                'compressed_total': total_size,
                'overall_ratio': overall_ratio,
                'algorithm_stats': algo_stats,
                'algorithm_used': self.algorithm
            }
            
            logging.info(f"Архив создан: {output_path}")
            logging.info(f"Размер архива: {total_size} байт")
            logging.info(f"Общий коэффициент сжатия: {overall_ratio:.2%}")
            logging.info(f"Использованные алгоритмы: {algo_stats}")
            
            # Отладочная информация
            logging.debug(f"Структура архива:")
            logging.debug(f"  Заголовок: {len(header_bytes)} байт")
            for i, meta in enumerate(file_metadata):
                if not meta['is_dir']:
                    logging.debug(f"  Файл {meta['path']}: смещение={meta['offset']}, "
                                f"размер={meta['compressed_size']}, алгоритм={meta['algorithm']}")
            
            return stats
                
        except Exception as e:
            logging.error(f"Ошибка создания архива: {e}")
            import traceback
            logging.error(traceback.format_exc())
            raise


def main():
    parser = argparse.ArgumentParser(
        description='Архиватор с поддержкой BWT+MTF+RLE и LZ77 алгоритмов'
    )
    
    # Группа для обычного режима
    parser.add_argument('--input', '-i', help='Входной файл или папка')
    parser.add_argument('--output', '-o', help='Выходной архив')
    parser.add_argument('--algorithm', '-a', choices=['auto', 'bwt', 'lz77'], 
                       default='auto', help='Алгоритм сжатия')
    parser.add_argument('--verbose', '-v', action='store_true', help='Подробный вывод')
    parser.add_argument('--test', '-t', action='store_true', 
                       help='Тестовый режим (сравнение алгоритмов)')
    
    args = parser.parse_args()
    
    # Если включен тестовый режим, сразу запускаем тесты
    if args.test:
        # Тестовый режим сравнения алгоритмов
        print("\n" + "="*70)
        print("СРАВНЕНИЕ АЛГОРИТМОВ СЖАТИЯ")
        print("="*70)
        
        test_cases = [
            (b"A" * 500 + b"B" * 300 + b"C" * 200, "Высокая избыточность"),
            (b"Hello World! " * 50, "Английский текст"),
            ("Привет мир! Тестируем алгоритмы. ".encode('utf-8') * 20, "Русский текст"),
            (bytes([i % 256 for i in range(1000)]), "Случайные данные"),
        ]
        
        results = []
        
        for data, description in test_cases:
            print(f"\n{description} ({len(data)} байт):")
            
            # BWT+MTF+RLE
            bwt_data, idx = perform_burrows_wheeler_transform(data)
            mtf_data = perform_move_to_front_transform(bwt_data)
            bwt_compressed = perform_run_length_encoding(mtf_data)
            bwt_size = len(bwt_compressed) + 4  # +4 для индекса BWT
            bwt_ratio = bwt_size / len(data) if len(data) > 0 else 0
            
            print(f"  BWT+MTF+RLE: {bwt_size:6d} байт ({bwt_ratio:.2%})")
            
            # LZ77
            lz77_compressed = b''
            lz77_ratio = 1.0
            if ImprovedLZ77Compressor:
                try:
                    lz77 = ImprovedLZ77Compressor()
                    lz77_compressed, lz77_stats = lz77.smart_compress(data)
                    lz77_ratio = len(lz77_compressed) / len(data) if len(data) > 0 else 0
                    print(f"  LZ77:        {len(lz77_compressed):6d} байт ({lz77_ratio:.2%})")
                except Exception as e:
                    print(f"  LZ77:        ошибка: {e}")
            else:
                print(f"  LZ77:        не доступен")
            
            best = "BWT" if bwt_ratio < lz77_ratio else "LZ77"
            results.append((description, bwt_ratio, lz77_ratio, best))
        
        print("\n" + "="*70)
        print("РЕЗУЛЬТАТЫ СРАВНЕНИЯ:")
        print("="*70)
        print(f"{'Тип данных':<25} {'BWT':<12} {'LZ77':<12} {'Лучший':<8}")
        print("-"*70)
        
        for desc, bwt_ratio, lz77_ratio, best in results:
            bwt_str = f"{bwt_ratio:.2%}" if bwt_ratio > 0 else "N/A"
            lz77_str = f"{lz77_ratio:.2%}" if lz77_ratio < 1.0 else "N/A"
            print(f"{desc:<25} {bwt_str:<12} {lz77_str:<12} {best:<8}")
        
        # Сводка
        bwt_better = sum(1 for _, bwt, lz77, _ in results if bwt < lz77)
        lz77_better = sum(1 for _, bwt, lz77, _ in results if lz77 < bwt)
        
        print("-"*70)
        print(f"ИТОГО: BWT лучше в {bwt_better} случаях, LZ77 лучше в {lz77_better} случаях")
        print("="*70)
        
        return 0
    
    # Обычный режим - проверяем обязательные аргументы
    if not args.input or not args.output:
        parser.error("В обычном режиме требуются --input и --output")
    
    # Настройка логирования для обычного режима
    level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(level=level, format='[%(levelname)s] %(message)s')
    
    # Основной режим архивации
    archiver = MultiAlgorithmArchiver(algorithm=args.algorithm)
    
    try:
        stats = archiver.create_archive(args.input, args.output)
        
        # Вывод статистики
        print("\n" + "="*60)
        print("СТАТИСТИКА АРХИВАЦИИ")
        print("="*60)
        print(f"Алгоритм: {archiver.ALGORITHMS[args.algorithm]}")
        print(f"Файлов обработано: {stats['files_processed']}")
        print(f"Исходный размер: {stats['original_total']:,} байт")
        print(f"Размер архива: {stats['compressed_total']:,} байт")
        print(f"Общий коэффициент: {stats['overall_ratio']:.2%}")
        
        if stats['algorithm_stats']:
            print(f"Использование алгоритмов:")
            for algo, count in stats['algorithm_stats'].items():
                print(f"  {algo}: {count} файлов")
        
        print("="*60)
        
        return 0
        
    except Exception as e:
        print(f"\nОшибка: {e}")
        logging.error(f"Ошибка: {e}")
        return 1


if __name__ == '__main__':
    sys.exit(main())