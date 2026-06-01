#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
from datetime import datetime
from threading import Thread
from api_client import get_requests_list, get_request_template, substitute_markers, send_request
from db import load_config, copy_index_to_keys, init_config_table
from config import BASE_URL

class RequestApp:
    def __init__(self, root):
        self.root = root
        self.root.title("API Client (с нумерацией команд)")
        self.root.geometry("1400x820")
        # Инициализация таблицы config (если ещё не создана)
        init_config_table()
        self.config = load_config()

        main_frame = ttk.Frame(root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Левая панель: список команд с номерами
        left_frame = ttk.LabelFrame(main_frame, text="Команды (пронумерованы)")
        left_frame.pack(side=tk.LEFT, fill=tk.Y, padx=5, pady=5)
        self.listbox = tk.Listbox(left_frame, width=45, height=30)
        self.listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar = ttk.Scrollbar(left_frame, orient=tk.VERTICAL, command=self.listbox.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.listbox.config(yscrollcommand=scrollbar.set)

        commands = get_requests_list()
        for idx, name in enumerate(commands, start=1):
            self.listbox.insert(tk.END, f"{idx:2d}. {name}")
        self.listbox.bind('<<ListboxSelect>>', self.on_select)

        # Центральная панель: JSON + форма
        center_frame = ttk.Frame(main_frame)
        center_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)

        # JSON редактор
        json_frame = ttk.LabelFrame(center_frame, text="Редактор JSON (Payload)")
        json_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        self.payload_text = scrolledtext.ScrolledText(json_frame, height=14, font=("Courier", 10))
        self.payload_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        btn_json = ttk.Frame(json_frame)
        btn_json.pack(fill=tk.X, padx=5, pady=5)
        self.send_btn = ttk.Button(btn_json, text="Отправить", command=self.send_request)
        self.send_btn.pack(side=tk.LEFT, padx=5)
        self.reset_btn = ttk.Button(btn_json, text="Сбросить к шаблону", command=self.reset_payload)
        self.reset_btn.pack(side=tk.LEFT, padx=5)
        self.reload_btn = ttk.Button(btn_json, text="Загрузить из БД", command=self.reload_config)
        self.reload_btn.pack(side=tk.LEFT, padx=5)
        self.create_keys_btn = ttk.Button(btn_json, text="Создать таблицу keys из index", command=self.create_keys_table_action)
        self.create_keys_btn.pack(side=tk.LEFT, padx=5)

        # Форма быстрого редактирования
        form_frame = ttk.LabelFrame(center_frame, text="Быстрое редактирование параметров (правый клик -> копировать/вставить)")
        form_frame.pack(fill=tk.X, padx=5, pady=5)

        self.form_vars = {}
        fields = [
            ("assignmentCompositionUid", "UID назначения (assignmentCompositionUid)"),
            ("compositionUid", "Composition UID (для GET-запроса)"),
            ("code", "Код процедуры"),
            ("doctorName", "ФИО врача"),
            ("doctorJob", "Должность врача"),
            ("workplaceId", "ID рабочего места"),
            ("resultCompositionUid", "UID результата"),
            ("careCaseId", "ID случая лечения"),
            ("patientId", "ID пациента"),
            ("ehrId", "ID ЭМК"),
            ("assignmentName", "Название назначения"),
        ]
        for i, (key, label) in enumerate(fields):
            ttk.Label(form_frame, text=f"{label}:").grid(row=i, column=0, sticky=tk.W, padx=5, pady=2)
            var = tk.StringVar()
            entry = ttk.Entry(form_frame, textvariable=var, width=50)
            entry.grid(row=i, column=1, padx=5, pady=2, sticky=tk.W)
            self.form_vars[key] = var
            self._add_copy_paste_menu(entry)

        btn_form = ttk.Frame(form_frame)
        btn_form.grid(row=len(fields), column=0, columnspan=2, pady=10)
        ttk.Button(btn_form, text="Загрузить в форму (из JSON)", command=self.load_json_to_form).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_form, text="Обновить JSON из формы", command=self.update_json_from_form).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_form, text="Очистить форму", command=self.clear_form).pack(side=tk.LEFT, padx=5)

        # Правая панель: ответ
        right_frame = ttk.LabelFrame(main_frame, text="Ответ сервера")
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=5, pady=5)

        auth_frame = ttk.LabelFrame(right_frame, text="Авторизация")
        auth_frame.pack(fill=tk.X, padx=5, pady=5)
        ttk.Label(auth_frame, text="X-Tenant-Id:").grid(row=0, column=0, padx=5, pady=2)
        self.tenant_var = tk.StringVar(value="14932313369")
        ttk.Entry(auth_frame, textvariable=self.tenant_var, width=20).grid(row=0, column=1, padx=5)
        ttk.Label(auth_frame, text="X-User-Id:").grid(row=0, column=2, padx=5, pady=2)
        self.user_var = tk.StringVar(value="1")
        ttk.Entry(auth_frame, textvariable=self.user_var, width=10).grid(row=0, column=3, padx=5)

        self.response_text = scrolledtext.ScrolledText(right_frame, height=25, font=("Courier", 10))
        self.response_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.current_template = None
        self.current_method = None
        self.current_path = None

    def _add_copy_paste_menu(self, widget):
        menu = tk.Menu(widget, tearoff=0)
        menu.add_command(label="Копировать", command=lambda: widget.event_generate("<<Copy>>"))
        menu.add_command(label="Вставить", command=lambda: widget.event_generate("<<Paste>>"))
        menu.add_separator()
        menu.add_command(label="Очистить", command=lambda: widget.delete(0, tk.END))
        def show_menu(event):
            menu.post(event.x_root, event.y_root)
        widget.bind("<Button-3>", show_menu)

    def on_select(self, event):
        selection = self.listbox.curselection()
        if not selection: return
        selected_text = self.listbox.get(selection[0])
        if ". " in selected_text:
            name = selected_text.split(". ", 1)[1]
        else:
            name = selected_text
        method, path, template = get_request_template(name)
        if not method: return
        self.current_method, self.current_path, self.current_template = method, path, template
        self.reset_payload()

    def reset_payload(self):
        if self.current_template is None: return
        pretty = json.dumps(self.current_template, indent=2, ensure_ascii=False)
        self.payload_text.delete(1.0, tk.END)
        self.payload_text.insert(1.0, pretty)
        self.clear_form()

    def reload_config(self):
        try:
            new_config = load_config()
            self.config.update(new_config)
            text = self.payload_text.get(1.0, tk.END).strip()
            if text:
                resolved = substitute_markers(json.loads(text), self.config)
                self.payload_text.delete(1.0, tk.END)
                self.payload_text.insert(1.0, json.dumps(resolved, indent=2, ensure_ascii=False))
            self.response_text.insert(tk.END, f"[{datetime.now().strftime('%H:%M:%S')}] Конфигурация обновлена\n")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def load_json_to_form(self):
        try:
            text = self.payload_text.get(1.0, tk.END).strip()
            if not text: return
            payload = json.loads(text)
            def find(obj, key):
                if isinstance(obj, dict):
                    for k, v in obj.items():
                        if k == key: return v
                        res = find(v, key)
                        if res is not None: return res
                elif isinstance(obj, list):
                    for item in obj:
                        res = find(item, key)
                        if res is not None: return res
                return None
            for key, var in self.form_vars.items():
                val = find(payload, key)
                if val is not None:
                    var.set(str(val) if not isinstance(val, (dict, list)) else json.dumps(val, ensure_ascii=False))
                else:
                    var.set("")
            self.response_text.insert(tk.END, f"[{datetime.now().strftime('%H:%M:%S')}] Значения скопированы из JSON в форму.\n")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось загрузить из JSON: {e}")

    def update_json_from_form(self):
        try:
            text = self.payload_text.get(1.0, tk.END).strip()
            payload = json.loads(text) if text else {}
            def update(obj, key, value):
                if isinstance(obj, dict):
                    if key in obj:
                        obj[key] = value
                        return True
                    for k, v in obj.items():
                        if update(v, key, value): return True
                elif isinstance(obj, list):
                    for item in obj:
                        if update(item, key, value): return True
                return False
            for key, var in self.form_vars.items():
                val = var.get().strip()
                if val:
                    try: val = json.loads(val)
                    except: pass
                    if not update(payload, key, val):
                        payload[key] = val
            self.payload_text.delete(1.0, tk.END)
            self.payload_text.insert(1.0, json.dumps(payload, indent=2, ensure_ascii=False))
            self.response_text.insert(tk.END, f"[{datetime.now().strftime('%H:%M:%S')}] JSON обновлён из формы.\n")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось обновить JSON: {e}")

    def clear_form(self):
        for var in self.form_vars.values():
            var.set("")
        self.response_text.insert(tk.END, f"[{datetime.now().strftime('%H:%M:%S')}] Форма очищена.\n")

    def send_request(self):
        if self.current_method is None:
            messagebox.showwarning("Ошибка", "Выберите команду")
            return
        try:
            text = self.payload_text.get(1.0, tk.END).strip()
            payload = json.loads(text) if text else None
            if payload:
                payload = substitute_markers(payload, self.config)
                def has_markers(obj):
                    if isinstance(obj, str) and (obj.startswith('@config:') or obj == '@now_iso'): return True
                    if isinstance(obj, dict): return any(has_markers(v) for v in obj.values())
                    if isinstance(obj, list): return any(has_markers(i) for i in obj)
                    return False
                if has_markers(payload):
                    messagebox.showwarning("Маркеры", "Остались незаменённые маркеры. Нажмите 'Загрузить из БД'")
                    return
            url = BASE_URL + self.current_path
            tenant, user = self.tenant_var.get().strip(), self.user_var.get().strip()
            def _send():
                self.send_btn.config(state=tk.DISABLED)
                self.response_text.insert(tk.END, f"\n--- {datetime.now().strftime('%H:%M:%S')} {self.current_method} {url}\n")
                if payload: self.response_text.insert(tk.END, f"Payload: {json.dumps(payload, indent=2, ensure_ascii=False)}\n")
                status, data, err = send_request(self.current_method, url, payload, tenant, user)
                if err: self.response_text.insert(tk.END, f"Ошибка: {err}\n")
                else:
                    self.response_text.insert(tk.END, f"Статус: {status}\n")
                    if data: self.response_text.insert(tk.END, f"Ответ:\n{json.dumps(data, indent=2, ensure_ascii=False) if isinstance(data, dict) else data[:1000]}\n")
                self.send_btn.config(state=tk.NORMAL)
                self.response_text.see(tk.END)
            Thread(target=_send).start()
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def create_keys_table_action(self):
        def _run():
            self.create_keys_btn.config(state=tk.DISABLED)
            try:
                count = copy_index_to_keys()
                msg = f"[{datetime.now().strftime('%H:%M:%S')}] Таблица keys успешно создана и заполнена {count} строками из index.\n"
                self.response_text.insert(tk.END, msg)
            except Exception as e:
                err_msg = f"[{datetime.now().strftime('%H:%M:%S')}] Ошибка: {e}\n"
                self.response_text.insert(tk.END, err_msg)
                messagebox.showerror("Ошибка", str(e))
            finally:
                self.create_keys_btn.config(state=tk.NORMAL)
                self.response_text.see(tk.END)
        Thread(target=_run).start()

if __name__ == "__main__":
    root = tk.Tk()
    app = RequestApp(root)
    root.mainloop()