import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
import os
import sys
import subprocess
import time
from datetime import datetime
import json

class BWTArchiverGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Архиватор BWT+MTF+RLE + LZ77 - Курсовая работа")
        self.root.geometry("850x700")
        self.root.resizable(True, True)
        
        # Настройка стилей в соответствии с требованиями ГОСТ
        self.setup_styles()
        
        # Переменные
        self.input_path = tk.StringVar()
        self.output_path = tk.StringVar()
        self.status_text = tk.StringVar(value="Готов к работе")
        self.algorithm_var = tk.StringVar(value="auto")
        self.compression_mode_var = tk.StringVar(value="single")
        self.operation_in_progress = False
        
        # Создание интерфейса
        self.create_widgets()
        
        # Центрирование окна
        self.center_window()
        
        # Создание меню (требование: поддержка консольных параметров)
        self.create_menu()
        
    def setup_styles(self):
        """Настройка стилей элементов в соответствии с ГОСТ"""
        style = ttk.Style()
        style.theme_use('clam')
        
        # Шрифт с засечками, 14 пт как в требованиях
        font_size = 10  # Для GUI немного меньше
        
        style.configure("Title.TLabel", 
                       font=("Times New Roman", 14, "bold"),
                       foreground="#2c3e50")
        style.configure("Header.TLabel",
                       font=("Times New Roman", 11, "bold"),
                       foreground="#34495e")
        style.configure("Status.TLabel",
                       font=("Times New Roman", 9),
                       foreground="#7f8c8d")
        style.configure("TButton",
                       font=("Times New Roman", 10))
        style.configure("TRadiobutton",
                       font=("Times New Roman", 10))
        style.configure("TCheckbutton",
                       font=("Times New Roman", 10))
        
    def create_menu(self):
        """Создание меню программы"""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        # Меню "Файл"
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Файл", menu=file_menu)
        file_menu.add_command(label="Открыть файл...", command=self.browse_input)
        file_menu.add_command(label="Сохранить как...", command=self.browse_output)
        file_menu.add_separator()
        file_menu.add_command(label="Выход", command=self.root.quit)
        
        # Меню "Операции"
        operation_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Операции", menu=operation_menu)
        operation_menu.add_command(label="Сжать файл", command=self.compress_file)
        operation_menu.add_command(label="Распаковать файл", command=self.decompress_file)
        operation_menu.add_separator()
        operation_menu.add_command(label="Сравнить алгоритмы", command=self.compare_algorithms)
        
        # Меню "Алгоритмы"
        algorithm_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Алгоритмы", menu=algorithm_menu)
        algorithm_menu.add_radiobutton(label="Автоматический выбор", 
                                      variable=self.algorithm_var, 
                                      value="auto")
        algorithm_menu.add_radiobutton(label="BWT+MTF+RLE", 
                                      variable=self.algorithm_var, 
                                      value="bwt")
        algorithm_menu.add_radiobutton(label="LZ77", 
                                      variable=self.algorithm_var, 
                                      value="lz77")
        
        # Меню "Тестирование" (требование: тестирование по методам «белый/черный» ящик)
        test_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Тестирование", menu=test_menu)
        test_menu.add_command(label="Запустить unit-тесты", command=self.run_tests)
        test_menu.add_command(label="Тест скорости работы", command=self.run_speed_test)
        test_menu.add_command(label="Тест корректности", command=self.run_correctness_test)
        
        # Меню "Справка"
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Справка", menu=help_menu)
        help_menu.add_command(label="О программе", command=self.show_about)
        help_menu.add_command(label="Руководство пользователя", command=self.show_help)
        
    def center_window(self):
        """Центрирование окна на экране"""
        self.root.update_idletasks()
        width = self.root.winfo_width()
        height = self.root.winfo_height()
        x = (self.root.winfo_screenwidth() // 2) - (width // 2)
        y = (self.root.winfo_screenheight() // 2) - (height // 2)
        self.root.geometry(f'{width}x{height}+{x}+{y}')
    
    def create_widgets(self):
        """Создание всех элементов интерфейса"""
        # Главный контейнер с отступами как в ГОСТ
        main_frame = ttk.Frame(self.root, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Заголовок (как титульный лист в отчете)
        title_label = ttk.Label(main_frame, 
                               text="📦 Архиватор с алгоритмами BWT+MTF+RLE и LZ77\n"
                                    "Курсовая работа по дисциплине «Методы программирования»\n"
                                    "РТУ МИРЭА, Институт кибернетики, Кафедра №252",
                               style="Title.TLabel",
                               justify=tk.CENTER)
        title_label.pack(pady=(0, 20))
        
        # Фрейм настроек сжатия
        settings_frame = ttk.LabelFrame(main_frame, text="Настройки сжатия", padding="15")
        settings_frame.pack(fill=tk.X, pady=(0, 15))
        
        settings_grid = ttk.Frame(settings_frame)
        settings_grid.pack(fill=tk.X)
        
        # Выбор алгоритма
        ttk.Label(settings_grid, text="Алгоритм:", style="Header.TLabel").grid(
            row=0, column=0, sticky=tk.W, padx=(0, 10), pady=5)
        
        algorithms_frame = ttk.Frame(settings_grid)
        algorithms_frame.grid(row=0, column=1, sticky=tk.W, pady=5)
        
        ttk.Radiobutton(algorithms_frame, text="Автоматический выбор", 
                       variable=self.algorithm_var, value="auto").pack(side=tk.LEFT, padx=(0, 10))
        ttk.Radiobutton(algorithms_frame, text="BWT+MTF+RLE", 
                       variable=self.algorithm_var, value="bwt").pack(side=tk.LEFT, padx=(0, 10))
        ttk.Radiobutton(algorithms_frame, text="LZ77", 
                       variable=self.algorithm_var, value="lz77").pack(side=tk.LEFT)
        
        # Режим работы
        ttk.Label(settings_grid, text="Режим:", style="Header.TLabel").grid(
            row=1, column=0, sticky=tk.W, padx=(0, 10), pady=5)
        
        mode_frame = ttk.Frame(settings_grid)
        mode_frame.grid(row=1, column=1, sticky=tk.W, pady=5)
        
        ttk.Radiobutton(mode_frame, text="Одиночный файл", 
                       variable=self.compression_mode_var, value="single").pack(side=tk.LEFT, padx=(0, 10))
        ttk.Radiobutton(mode_frame, text="Папка (дерево файлов)", 
                       variable=self.compression_mode_var, value="folder").pack(side=tk.LEFT)
        
        settings_grid.columnconfigure(1, weight=1)
        
        # Фрейм ввода файла
        input_frame = ttk.LabelFrame(main_frame, text="Входные данные", padding="15")
        input_frame.pack(fill=tk.X, pady=(0, 15))
        
        input_grid = ttk.Frame(input_frame)
        input_grid.pack(fill=tk.X)
        
        ttk.Label(input_grid, text="Путь:", style="Header.TLabel").grid(
            row=0, column=0, sticky=tk.W, padx=(0, 10), pady=5)
        
        input_entry = ttk.Entry(input_grid, textvariable=self.input_path, 
                               state="readonly", width=50)
        input_entry.grid(row=0, column=1, sticky=tk.EW, padx=(0, 10), pady=5)
        
        ttk.Button(input_grid, text="Обзор...", 
                  command=self.browse_input, width=12).grid(
            row=0, column=2, padx=5, pady=5)
        
        input_grid.columnconfigure(1, weight=1)
        
        # Фрейм вывода файла
        output_frame = ttk.LabelFrame(main_frame, text="Выходные данные", padding="15")
        output_frame.pack(fill=tk.X, pady=(0, 15))
        
        output_grid = ttk.Frame(output_frame)
        output_grid.pack(fill=tk.X)
        
        ttk.Label(output_grid, text="Результат:", style="Header.TLabel").grid(
            row=0, column=0, sticky=tk.W, padx=(0, 10), pady=5)
        
        output_entry = ttk.Entry(output_grid, textvariable=self.output_path, width=50)
        output_entry.grid(row=0, column=1, sticky=tk.EW, padx=(0, 10), pady=5)
        
        ttk.Button(output_grid, text="Обзор...", 
                  command=self.browse_output, width=12).grid(
            row=0, column=2, padx=5, pady=5)
        
        output_grid.columnconfigure(1, weight=1)
        
        # Панель кнопок операций
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X, pady=(0, 20))
        
        # Кнопка сжатия
        self.compress_btn = ttk.Button(button_frame, text="📦 Сжать",
                                      command=self.compress_file,
                                      style="Accent.TButton",
                                      state=tk.NORMAL)
        self.compress_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        # Кнопка распаковки
        self.decompress_btn = ttk.Button(button_frame, text="📤 Распаковать",
                                        command=self.decompress_file,
                                        state=tk.NORMAL)
        self.decompress_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        # Кнопка сравнения алгоритмов
        ttk.Button(button_frame, text="⚖ Сравнить алгоритмы",
                  command=self.compare_algorithms).pack(side=tk.LEFT, padx=(0, 10))
        
        # Кнопка тестов
        ttk.Button(button_frame, text="🧪 Тесты",
                  command=self.run_tests).pack(side=tk.LEFT)
        
        # Кнопка очистки логов
        ttk.Button(button_frame, text="🗑 Очистить логи",
                  command=self.clear_logs).pack(side=tk.RIGHT)
        
        # Прогресс-бар
        self.progress = ttk.Progressbar(main_frame, mode='indeterminate', length=100)
        self.progress.pack(fill=tk.X, pady=(0, 10))
        
        # Лог операций с подписью как в ГОСТ
        log_frame = ttk.LabelFrame(main_frame, text="Лог выполнения операций", padding="10")
        log_frame.pack(fill=tk.BOTH, expand=True)
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=15,
                                                 wrap=tk.WORD,
                                                 font=("Consolas", 9))
        self.log_text.pack(fill=tk.BOTH, expand=True)
        
        # Статусная строка
        status_frame = ttk.Frame(main_frame)
        status_frame.pack(fill=tk.X, pady=(10, 0))
        
        ttk.Label(status_frame, textvariable=self.status_text,
                 style="Status.TLabel").pack(side=tk.LEFT)
        
        # Индикатор статуса
        self.status_indicator = tk.Canvas(status_frame, width=20, height=20)
        self.status_indicator.pack(side=tk.RIGHT)
        self.set_status_indicator("ready")
    
    def set_status_indicator(self, status):
        """Установка индикатора статуса"""
        self.status_indicator.delete("all")
        colors = {
            "ready": "#2ecc71",      # Зеленый
            "working": "#f39c12",    # Оранжевый
            "error": "#e74c3c"       # Красный
        }
        color = colors.get(status, "#95a5a6")
        self.status_indicator.create_oval(5, 5, 15, 15, fill=color, outline="")
    
    def browse_input(self):
        """Выбор входного файла или папки"""
        mode = self.compression_mode_var.get()
        
        if mode == "single":
            filename = filedialog.askopenfilename(
                title="Выберите файл для обработки",
                filetypes=[
                    ("Все файлы", "*.*"),
                    ("Текстовые файлы", "*.txt;*.csv;*.json;*.xml;*.md"),
                    ("Сжатые файлы BWR", "*.bwr"),
                    ("Исходный код", "*.py;*.java;*.cpp;*.js;*.html"),
                    ("Двоичные файлы", "*.bin;*.dat")
                ]
            )
        else:  # folder mode
            filename = filedialog.askdirectory(
                title="Выберите папку для архивации"
            )
        
        if filename:
            self.input_path.set(filename)
            
            # Автоматическое имя выходного файла
            if mode == "single":
                base_name, ext = os.path.splitext(filename)
                
                if ext.lower() == '.bwr':
                    # Если выбран .bwr файл - предлагаем распаковать
                    self.output_path.set(base_name + '_decoded')
                else:
                    # Если выбран обычный файл - предлагаем сжать
                    self.output_path.set(base_name + '.bwr')
            else:
                # Для папки
                folder_name = os.path.basename(filename.rstrip('/\\'))
                parent_dir = os.path.dirname(filename)
                self.output_path.set(os.path.join(parent_dir, folder_name + '.bwr'))
    
    def browse_output(self):
        """Выбор выходного файла"""
        mode = self.compression_mode_var.get()
        
        if mode == "single":
            filename = filedialog.asksaveasfilename(
                title="Сохранить результат как",
                defaultextension=".bwr",
                filetypes=[
                    ("Сжатые файлы BWR", "*.bwr"),
                    ("Все файлы", "*.*")
                ]
            )
        else:
            filename = filedialog.askdirectory(
                title="Выберите папку для распаковки"
            )
        
        if filename:
            self.output_path.set(filename)
    
    def log_message(self, message, level="INFO"):
        """Добавление сообщения в лог с оформлением как в ГОСТ"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        colors = {
            "INFO": "black",
            "SUCCESS": "green",
            "WARNING": "orange",
            "ERROR": "red",
            "DEBUG": "gray"
        }
        
        self.log_text.config(state=tk.NORMAL)
        
        # Добавляем временную метку
        self.log_text.insert(tk.END, f"[{timestamp}] ", "timestamp")
        
        # Добавляем уровень
        tag_name = f"level_{level}"
        self.log_text.tag_configure(tag_name, foreground=colors.get(level, "black"))
        self.log_text.insert(tk.END, f"[{level}] ", tag_name)
        
        # Добавляем сообщение
        self.log_text.insert(tk.END, f"{message}\n")
        
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)
        
        # Обновляем статус
        if level in ["ERROR", "SUCCESS"]:
            self.status_text.set(message)
            self.set_status_indicator("error" if level == "ERROR" else "ready")
    
    def clear_logs(self):
        """Очистка логов"""
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state=tk.DISABLED)
        self.log_message("Лог очищен", "INFO")
    
    def toggle_buttons(self, state):
        """Блокировка/разблокировка кнопок"""
        self.compress_btn.config(state=state)
        self.decompress_btn.config(state=state)
        self.operation_in_progress = (state == tk.DISABLED)
    
    def validate_paths(self, operation):
        """Проверка корректности путей в соответствии с требованиями"""
        input_path = self.input_path.get()
        output_path = self.output_path.get()
        mode = self.compression_mode_var.get()
        
        if not input_path:
            messagebox.showwarning("Внимание", "Выберите входной файл или папку")
            return False
        
        if not os.path.exists(input_path):
            messagebox.showerror("Ошибка", f"Входной путь не существует:\n{input_path}")
            return False
        
        if not output_path:
            messagebox.showwarning("Внимание", "Укажите путь для выходного файла/папки")
            return False
        
        # Проверка для операций сжатия
        if operation == "compress":
            if mode == "single" and input_path.lower().endswith('.bwr'):
                response = messagebox.askyesno("Подтверждение",
                                             "Вы пытаетесь сжать уже сжатый файл (.bwr).\n"
                                             "Продолжить?")
                if not response:
                    return False
            
            # Проверка доступности директории для записи
            if mode == "single":
                output_dir = os.path.dirname(output_path) or "."
            else:
                output_dir = os.path.dirname(output_path) if output_path.endswith('.bwr') else output_path
            
            if not os.path.exists(output_dir):
                try:
                    os.makedirs(output_dir)
                except Exception as e:
                    messagebox.showerror("Ошибка",
                                       f"Не удалось создать директорию:\n{output_dir}\n"
                                       f"Ошибка: {str(e)}")
                    return False
        
        # Проверка для операций распаковки
        elif operation == "decompress":
            if mode == "single" and not input_path.lower().endswith('.bwr'):
                response = messagebox.askyesno("Подтверждение",
                                             "Файл не имеет расширения .bwr.\n"
                                             "Вы уверены, что это сжатый файл?")
                if not response:
                    return False
        
        return True
    
    def run_command(self, command, operation_name):
        """Запуск команды в отдельном потоке"""
        self.toggle_buttons(tk.DISABLED)
        self.progress.start(10)
        self.set_status_indicator("working")
        self.status_text.set(f"{operation_name}...")
        
        self.log_message(f"Начало операции: {operation_name}", "INFO")
        self.log_message(f"Команда: {command}", "DEBUG")
        
        def execute_command():
            try:
                start_time = time.time()
                
                # Запускаем процесс
                process = subprocess.Popen(
                    command,
                    shell=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding='utf-8',
                    errors='ignore'
                )
                
                stdout_lines = []
                stderr_lines = []
                
                # Читаем вывод в реальном времени
                while True:
                    output = process.stdout.readline()
                    if output:
                        stdout_lines.append(output.strip())
                        self.log_message(f"OUT: {output.strip()}", "DEBUG")
                    
                    error = process.stderr.readline()
                    if error:
                        stderr_lines.append(error.strip())
                        self.log_message(f"ERR: {error.strip()}", "DEBUG")
                    
                    if output == '' and error == '' and process.poll() is not None:
                        break
                
                # Ждем завершения
                return_code = process.wait()
                elapsed_time = time.time() - start_time
                
                # Обрабатываем результат
                self.root.after(0, self.process_command_result,
                              return_code, stdout_lines, stderr_lines,
                              elapsed_time, operation_name)
                
            except Exception as e:
                self.root.after(0, self.process_command_error, str(e), operation_name)
        
        # Запускаем в отдельном потоке
        thread = threading.Thread(target=execute_command, daemon=True)
        thread.start()
    
    def process_command_result(self, return_code, stdout, stderr, elapsed_time, operation_name):
        """Обработка результата выполнения команды"""
        self.progress.stop()
        
        if return_code == 0:
            # Успех
            self.log_message(f"Операция '{operation_name}' завершена успешно за {elapsed_time:.2f} сек", "SUCCESS")
            
            # Анализируем вывод для полезной информации
            for line in stdout + stderr:
                if any(keyword in line.lower() for keyword in ['размер', 'size', 'байт', 'bytes']):
                    self.log_message(f"Информация: {line}", "INFO")
                elif any(keyword in line.lower() for keyword in ['коэффициент', 'ratio', 'сжатия', 'compression']):
                    self.log_message(f"Результат: {line}", "SUCCESS")
                elif 'алгоритм' in line.lower() or 'algorithm' in line.lower():
                    self.log_message(f"Алгоритм: {line}", "INFO")
            
            messagebox.showinfo("Успех", 
                              f"{operation_name} завершена успешно!\n"
                              f"Время выполнения: {elapsed_time:.2f} секунд")
        else:
            # Ошибка
            error_msg = f"Ошибка при выполнении '{operation_name}' (код: {return_code})"
            self.log_message(error_msg, "ERROR")
            
            # Выводим детали ошибки
            for line in stderr:
                if line.strip():
                    self.log_message(f"Ошибка: {line}", "ERROR")
            
            messagebox.showerror("Ошибка",
                               f"{error_msg}\n"
                               f"Проверьте лог для деталей.")
        
        self.toggle_buttons(tk.NORMAL)
    
    def process_command_error(self, error_message, operation_name):
        """Обработка ошибки выполнения команды"""
        self.progress.stop()
        self.log_message(f"Исключение при выполнении '{operation_name}': {error_message}", "ERROR")
        messagebox.showerror("Ошибка", 
                           f"Неожиданная ошибка при выполнении операции:\n{error_message}")
        self.toggle_buttons(tk.NORMAL)
    
    def compress_file(self):
        """Сжатие файла или папки"""
        if not self.validate_paths("compress"):
            return

        input_path = self.input_path.get()
        output_path = self.output_path.get()
        algorithm = self.algorithm_var.get()
        
        # Проверяем наличие encoder.py
        if not os.path.exists("encoder.py"):
            messagebox.showerror("Ошибка", "encoder.py не найден!")
            return
        
        # Формируем команду для encoder.py
        cmd = f'py encoder.py --input "{input_path}" --output "{output_path}" --algorithm {algorithm}'
        
        if hasattr(self, 'verbose_mode') and self.verbose_mode.get():
            cmd += " --verbose"
        
        self.run_command(cmd, f"Сжатие ({algorithm})")

    def decompress_file(self):
        """Распаковка файла"""
        if not self.validate_paths("decompress"):
            return

        input_path = self.input_path.get()
        output_path = self.output_path.get()
        
        # Проверяем наличие decoder.py
        if not os.path.exists("decoder.py"):
            messagebox.showerror("Ошибка", "decoder.py не найден!")
            return
        
        # Формируем команду для decoder.py
        cmd = f'py decoder.py --input "{input_path}" --output "{output_path}"'
        
        self.run_command(cmd, "Распаковка")
    
    def compare_algorithms(self):
        """Сравнение алгоритмов сжатия"""
        cmd = 'py encoder.py --test'
        self.run_command(cmd, "Сравнение алгоритмов")
    
    def run_tests(self):
        """Запуск unit-тестов"""
        if not os.path.exists("test_archiver.py"):
            messagebox.showwarning("Предупреждение",
                                 "Файл test_archiver.py не найден.\n"
                                 "Создайте его из предоставленного кода.")
            return
    
        cmd = "py test_archiver.py"
        self.run_command(cmd, "Unit-тестирование")

    def run_speed_test(self):
        """Тест скорости работы программы"""
        self.log_message("Запуск теста скорости...", "INFO")
        
        try:
            import tempfile
            import os
            import time
            import subprocess
            
            # Получаем абсолютный путь к encoder.py
            encoder_path = os.path.join(os.path.dirname(__file__), "encoder.py")
            if not os.path.exists(encoder_path):
                encoder_path = "encoder.py"  # пробуем относительный путь
            
            with tempfile.TemporaryDirectory() as temp_dir:
                # Создаем тестовые файлы разных размеров
                test_cases = [
                    ("Маленький файл (100B)", b"X" * 100),
                    ("Средний файл (1KB)", b"Test data " * 100),
                    ("Большой файл (10KB)", b"A" * 5000 + b"B" * 3000 + b"C" * 2000),
                    ("Текст (русский, 5KB)", ("Тестовый текст для архивации " * 100).encode('utf-8')),
                ]
            
                algorithms = ['bwt', 'lz77']
                results = []
            
                for description, content_bytes in test_cases:  # изменено имя переменной
                    # Создаем файл
                    test_file = os.path.join(temp_dir, "test.txt")
                    with open(test_file, 'wb') as f:  # используем бинарный режим
                        f.write(content_bytes)
                
                    file_size = os.path.getsize(test_file)
                    self.log_message(f"\n📁 {description} ({file_size:,} байт)", "INFO")
                
                    for algo in algorithms:
                        # Сжатие с использованием encoder.py
                        archive_name = os.path.join(temp_dir, f"test_{algo}.bwr")
                        cmd = [sys.executable, encoder_path, "--input", test_file, 
                            "--output", archive_name, "--algorithm", algo]
                    
                        start = time.time()
                        try:
                            result = subprocess.run(cmd, capture_output=True, text=True, 
                                                encoding='utf-8', errors='ignore', timeout=60)
                            compress_time = time.time() - start
                        
                            if result.returncode == 0:
                                if os.path.exists(archive_name):
                                    archive_size = os.path.getsize(archive_name)
                                    ratio = archive_size / file_size if file_size > 0 else 0
                                    
                                    # Добавляем результат
                                    results.append({
                                        'description': description,
                                        'algorithm': algo,
                                        'compress_time': compress_time,
                                        'original_size': file_size,
                                        'compressed_size': archive_size,
                                        'ratio': ratio
                                    })
                                    
                                    self.log_message(f"  {algo.upper()}: Сжатие {compress_time:.3f}с, "
                                                f"коэффициент {ratio:.2%} ✅", "SUCCESS")
                                else:
                                    self.log_message(f"  {algo.upper()}: Архив не создан ❌", "ERROR")
                            else:
                                self.log_message(f"  {algo.upper()}: Ошибка выполнения ❌", "ERROR")
                                if result.stderr:
                                    self.log_message(f"    {result.stderr[:100]}", "DEBUG")
                        except subprocess.TimeoutExpired:
                            self.log_message(f"  {algo.upper()}: Превышено время ожидания ❌", "ERROR")
                        except Exception as e:
                            self.log_message(f"  {algo.upper()}: Исключение: {str(e)[:50]} ❌", "ERROR")
            
                # Вывод результатов
                if results:
                    self.log_message("\n" + "="*60, "INFO")
                    self.log_message("РЕЗУЛЬТАТЫ ТЕСТА СКОРОСТИ", "INFO")
                    self.log_message("="*60, "INFO")
                
                    # Группируем по описанию
                    for desc in set(r['description'] for r in results):
                        desc_results = [r for r in results if r['description'] == desc]
                        self.log_message(f"\n{desc}:", "INFO")
                        
                        for r in desc_results:
                            msg = (f"  {r['algorithm'].upper()}: "
                                f"время {r['compress_time']:.3f}с, "
                                f"размер {r['original_size']}→{r['compressed_size']} "
                                f"({r['ratio']:.2%})")
                            self.log_message(msg, "INFO")
                
                else:
                    self.log_message("Нет результатов для вывода", "WARNING")
            
                self.log_message("\n✅ Тест скорости завершен", "SUCCESS")
            
        except Exception as e:
            self.log_message(f"Ошибка теста скорости: {str(e)}", "ERROR")
            import traceback
            self.log_message(f"Трассировка: {traceback.format_exc()[:200]}", "DEBUG")    

    def run_correctness_test(self):
        """Тест корректности"""
        self.log_message("Запуск теста корректности...", "INFO")
        
        try:
            import tempfile
            import os
            import subprocess
            import hashlib
            
            # Получаем абсолютные пути к скриптам
            encoder_path = os.path.join(os.path.dirname(__file__), "encoder.py")
            decoder_path = os.path.join(os.path.dirname(__file__), "decoder.py")
            
            if not os.path.exists(encoder_path):
                encoder_path = "encoder.py"
            if not os.path.exists(decoder_path):
                decoder_path = "decoder.py"
            
            # Простые тестовые данные - исправляем структуру
            # Сначала строка, потом описание
            test_data = [
                ("Test string for compression", "Простой английский текст"),
                ("A" * 50 + "B" * 25 + "C" * 12, "Повторяющиеся данные"),
                ("Hello World! " * 10, "Текст с пробелами"),
                ("Тестовый текст на русском языке для проверки архивации", "Русский текст"),
            ]
        
            algorithms = ['bwt', 'lz77']
        
            passed = 0
            total = 0
        
            self.log_message("\n" + "="*50, "INFO")
            self.log_message("ТЕСТ КОРРЕКТНОСТИ АРХИВАТОРА", "INFO")
            self.log_message("="*50, "INFO")
        
            with tempfile.TemporaryDirectory() as temp_dir:
                for content_str, description in test_data:
                    self.log_message(f"\n📄 Тест: {description} (длина: {len(content_str)})", "INFO")
                
                    for algo in algorithms:
                        total += 1
                        test_id = f"{algo}_{hashlib.md5(content_str.encode('utf-8')).hexdigest()[:8]}"
                    
                        # Создаем тестовый файл
                        test_file = os.path.join(temp_dir, f"test_{test_id}.txt")
                        with open(test_file, 'w', encoding='utf-8') as f:
                            f.write(content_str)
                    
                        # Вычисляем хеш оригинала
                        with open(test_file, 'rb') as f:
                            original_data = f.read()
                            original_hash = hashlib.sha256(original_data).hexdigest()
                        
                        self.log_message(f"  Оригинальный хеш: {original_hash[:16]}...", "DEBUG")
                    
                        # Сжатие
                        archive = os.path.join(temp_dir, f"test_{test_id}.bwr")
                        enc_cmd = [sys.executable, encoder_path, "--input", test_file, 
                                "--output", archive, "--algorithm", algo, "--verbose"]
                    
                        self.log_message(f"  Команда сжатия: {' '.join(enc_cmd)}", "DEBUG")
                        enc_result = subprocess.run(enc_cmd, capture_output=True, text=True, 
                                                encoding='utf-8', errors='ignore', timeout=30)
                    
                        if enc_result.returncode == 0:
                            if os.path.exists(archive):
                                archive_size = os.path.getsize(archive)
                                self.log_message(f"  {algo.upper()}: Сжатие успешно ✅ ({archive_size} байт)", "SUCCESS")
                            else:
                                self.log_message(f"  {algo.upper()}: Архив не создан ❌", "ERROR")
                                continue
                        else:
                            self.log_message(f"  {algo.upper()}: Ошибка сжатия ❌", "ERROR")
                            if enc_result.stderr:
                                self.log_message(f"    {enc_result.stderr[:200]}", "DEBUG")
                            continue
                        
                        # Распаковка
                        extract_dir = os.path.join(temp_dir, f"extract_{test_id}")
                        dec_cmd = [sys.executable, decoder_path, "--input", archive, 
                                "--output", extract_dir, "--verbose"]
                        
                        self.log_message(f"  Команда распаковки: {' '.join(dec_cmd)}", "DEBUG")
                        dec_result = subprocess.run(dec_cmd, capture_output=True, text=True,
                                                encoding='utf-8', errors='ignore', timeout=30)
                        
                        if dec_result.returncode == 0:
                            # Ищем распакованный файл
                            extracted_files = []
                            for root, dirs, files in os.walk(extract_dir):
                                for file in files:
                                    if file.endswith('.txt') or file == os.path.basename(test_file):
                                        extracted_files.append(os.path.join(root, file))
                            
                            if extracted_files:
                                extracted_file = extracted_files[0]
                                with open(extracted_file, 'rb') as f:
                                    extracted_data = f.read()
                                    extracted_hash = hashlib.sha256(extracted_data).hexdigest()
                                
                                self.log_message(f"    Распакованный хеш: {extracted_hash[:16]}...", "DEBUG")
                                
                                if original_hash == extracted_hash:
                                    self.log_message(f"    Распаковка успешна, хеши совпадают ✅", "SUCCESS")
                                    passed += 1
                                    
                                    # Дополнительная проверка - сравнение содержимого
                                    if original_data == extracted_data:
                                        self.log_message(f"    Данные идентичны byte-to-byte ✅", "DEBUG")
                                    else:
                                        # Найдем различия
                                        min_len = min(len(original_data), len(extracted_data))
                                        differences = 0
                                        for i in range(min_len):
                                            if original_data[i] != extracted_data[i]:
                                                differences += 1
                                                if differences <= 3:
                                                    self.log_message(f"      Различие на позиции {i}: "
                                                                f"{original_data[i]:02x} != {extracted_data[i]:02x}", "DEBUG")
                                        if len(original_data) != len(extracted_data):
                                            self.log_message(f"      Разная длина: {len(original_data)} != {len(extracted_data)}", "DEBUG")
                                        self.log_message(f"      Всего различий: {differences}", "DEBUG")
                                else:
                                    self.log_message(f"    ОШИБКА: хеши не совпадают ❌", "ERROR")
                                    
                                    # Сохраним проблемные файлы для анализа
                                    debug_dir = os.path.join(temp_dir, "debug")
                                    os.makedirs(debug_dir, exist_ok=True)
                                    with open(os.path.join(debug_dir, f"original_{test_id}.bin"), 'wb') as f:
                                        f.write(original_data)
                                    with open(os.path.join(debug_dir, f"extracted_{test_id}.bin"), 'wb') as f:
                                        f.write(extracted_data)
                                    
                                    self.log_message(f"    Файлы сохранены в {debug_dir} для анализа", "DEBUG")
                            else:
                                self.log_message(f"    ОШИБКА: файл не распакован ❌", "ERROR")
                                self.log_message(f"    Содержимое extract_dir:", "DEBUG")
                                for item in os.listdir(extract_dir):
                                    self.log_message(f"      {item}", "DEBUG")
                        else:
                            self.log_message(f"    ОШИБКА распаковки ❌", "ERROR")
                            if dec_result.stderr:
                                self.log_message(f"      {dec_result.stderr[:200]}", "DEBUG")

            # Итоги
            self.log_message("\n" + "="*50, "INFO")
            success_rate = passed / total if total > 0 else 0
        
            if success_rate == 1.0:
                self.log_message(f"✅ РЕЗУЛЬТАТ: {passed}/{total} тестов пройдено успешно!", "SUCCESS")
            elif success_rate >= 0.5:
                self.log_message(f"⚠ РЕЗУЛЬТАТ: {passed}/{total} тестов пройдено", "WARNING")
            else:
                self.log_message(f"❌ РЕЗУЛЬТАТ: {passed}/{total} тестов пройдено", "ERROR")
        
            self.log_message("="*50, "INFO")
            
            # Если есть ошибки, даем подсказки
            if passed < total:
                self.log_message("\n🔍 ВОЗМОЖНЫЕ ПРИЧИНЫ ОШИБОК:", "INFO")
                self.log_message("1. Проверьте работу encoder.py и decoder.py отдельно", "INFO")
                self.log_message("2. Убедитесь, что все алгоритмы (BWT, LZ77) корректно реализованы", "INFO")
                self.log_message("3. Проверьте кодировки файлов", "INFO")
                self.log_message("4. Запустите тесты вручную для отладки", "INFO")
        
        except subprocess.TimeoutExpired:
            self.log_message("❌ Тест превысил время ожидания (30 сек)", "ERROR")
        except Exception as e:
            self.log_message(f"Ошибка теста корректности: {type(e).__name__}: {str(e)}", "ERROR")
            import traceback
            self.log_message(f"Трассировка: {traceback.format_exc()[:300]}", "DEBUG")

    def show_about(self):
        """О программе"""
        about_text = """
Архиватор с алгоритмами BWT+MTF+RLE и LZ77

Курсовая работа по дисциплине «Методы программирования»
РТУ МИРЭА, Институт кибернетики
Базовая кафедра №252 «Информационная безопасность»

Студент: [ФИО студента]
Преподаватель: старший преподаватель А.В. Чуваев

Функциональность:
- Два алгоритма сжатия: BWT+MTF+RLE и LZ77
- Автоматический выбор оптимального алгоритма
- Поддержка одиночных файлов и папок (деревьев файлов)
- Проверка целостности данных
- Подробное логирование и статистика

Версия: 1.0 (2025)
        """
        messagebox.showinfo("О программе", about_text)
    
    def show_help(self):
        """Руководство пользователя"""
        help_text = """
РУКОВОДСТВО ПОЛЬЗОВАТЕЛЯ

1. Выбор режима работы:
   - Одиночный файл: работа с одним файлом
   - Папка: архивация/распаковка всей папки

2. Выбор алгоритма:
   - Автоматический: программа сама выберет лучший алгоритм
   - BWT+MTF+RLE: алгоритм на основе преобразования Барроуза-Уилера
   - LZ77: алгоритм скользящего окна

3. Основные операции:
   - Сжатие: преобразование файла/папки в архив .bwr
   - Распаковка: восстановление из архива .bwr
   - Сравнение алгоритмов: тестирование эффективности

4. Тестирование:
   - Unit-тесты: проверка корректности реализации
   - Тест скорости: измерение производительности
   - Тест корректности: проверка обратимости сжатия

5. Логирование:
   - Все операции записываются в лог
   - Подробная информация о процессе сжатия/распаковки
   - Статистика по эффективности сжатия

Формат архива .bwr:
- Заголовок с метаданными в формате JSON
- Информация о алгоритме сжатия для каждого файла
- Сохранение структуры папок и атрибутов файлов
        """
        
        # Создание отдельного окна для справки
        help_window = tk.Toplevel(self.root)
        help_window.title("Руководство пользователя")
        help_window.geometry("600x500")
        
        text_widget = scrolledtext.ScrolledText(help_window, wrap=tk.WORD, font=("Times New Roman", 10))
        text_widget.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        text_widget.insert(tk.END, help_text)
        text_widget.config(state=tk.DISABLED)
        
        ttk.Button(help_window, text="Закрыть", command=help_window.destroy).pack(pady=10)


def main():
    """Главная функция запуска GUI"""
    root = tk.Tk()
    
    # Настройка иконки (если есть)
    try:
        root.iconbitmap(default="icon.ico")
    except:
        pass
    
    # Заголовок как в требованиях
    root.title("Курсовая работа: Архиватор с алгоритмами BWT+MTF+RLE и LZ77")
    
    # Создание и запуск приложения
    app = BWTArchiverGUI(root)
    
    # Запуск главного цикла
    root.mainloop()


if __name__ == "__main__":
    main()