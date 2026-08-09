import os
import sys
import subprocess
import webbrowser
import tkinter as tk
from tkinter import messagebox, ttk

# Rutas e configuración
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))

# Rutas do contorno virtual externo en C:\venvs\contratos_win
VENV_DIR = r"C:\venvs\contratos_win"
VENV_PYTHON = os.path.join(VENV_DIR, "Scripts", "python.exe")
VENV_STREAMLIT = os.path.join(VENV_DIR, "Scripts", "streamlit.exe")

APP_SCRIPT = os.path.join(PROJECT_DIR, "app_streamlit.py")

processo_app = None

def esta_instalado():
    return os.path.exists(VENV_STREAMLIT)

def iniciar_servidor():
    global processo_app
    if not esta_instalado():
        messagebox.showerror("Erro", f"O contorno virtual non existe en '{VENV_DIR}'. Preme en 'Reinstalar Proxecto' primeiro.")
        return
    
    porto = entry_porto.get().strip() or "8501"
    
    if processo_app and processo_app.poll() is None:
        messagebox.showwarning("Aviso", "O servidor xa está en execución.")
        return

    cmd = [VENV_STREAMLIT, "run", APP_SCRIPT, "--server.port", porto, "--server.headless", "true"]
    processo_app = subprocess.Popen(cmd, cwd=PROJECT_DIR, creationflags=subprocess.CREATE_NO_WINDOW)
    
    lbl_estado.config(text=f"🟢 EN EXECUCIÓN (Porto {porto})", fg="green")
    btn_iniciar.config(state="disabled")
    btn_parar.config(state="normal")
    btn_abrir.config(state="normal")

def parar_servidor():
    global processo_app
    if processo_app:
        subprocess.call(['taskkill', '/F', '/T', '/PID', str(processo_app.pid)], creationflags=subprocess.CREATE_NO_WINDOW)
        processo_app = None
    
    lbl_estado.config(text="🔴 DETIDO", fg="red")
    btn_iniciar.config(state="normal")
    btn_parar.config(state="disabled")
    btn_abrir.config(state="disabled")

def abrir_navegador():
    porto = entry_porto.get().strip() or "8501"
    webbrowser.open(f"http://localhost:{porto}")

def recrear_proxecto():
    if messagebox.askyesno("Confirmar", f"Isto reinstalará o contorno virtual en '{VENV_DIR}' e os paquetes. Desexas continuar?"):
        parar_servidor()
        lbl_estado.config(text="⏳ Reinstalando contorno...", fg="orange")
        root.update()
        
        # Eliminar venv antigo se existe na ruta de C:\venvs
        subprocess.run(f'rmdir /s /q "{VENV_DIR}"', shell=True)
        
        # Crear novo venv en C:\venvs\contratos_win e instalar paquetes
        try:
            # Asegurarse de que o cartafol base C:\venvs existe
            os.makedirs(os.path.dirname(VENV_DIR), exist_ok=True)
            
            subprocess.run([sys.executable, "-m", "venv", VENV_DIR], check=True, creationflags=subprocess.CREATE_NO_WINDOW)
            subprocess.run([VENV_PYTHON, "-m", "pip", "install", "--upgrade", "pip"], check=True, creationflags=subprocess.CREATE_NO_WINDOW)
            subprocess.run([VENV_PYTHON, "-m", "pip", "install", "-r", "requirements.txt"], cwd=PROJECT_DIR, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
            
            messagebox.showinfo("Éxito", "Instalación completada correctamente.")
            lbl_estado.config(text="🔴 DETIDO", fg="red")
        except Exception as e:
            messagebox.showerror("Erro", f"Erro durante a instalación: {e}")
            lbl_estado.config(text="❌ Erro na instalación", fg="red")

# --- INTERFACE GRÁFICA ---
root = tk.Tk()
root.title("Controlador - Contratos Menores")
root.geometry("420x300")
root.resizable(False, False)

frame = ttk.Frame(root, padding=15)
frame.pack(fill="both", expand=True)

# Título
ttk.Label(frame, text="🏛️ Panel de Control do Servidor", font=("Arial", 12, "bold")).pack(pady=5)

# Estado
lbl_estado = tk.Label(frame, text="🔴 DETIDO", font=("Arial", 10, "bold"), fg="red")
lbl_estado.pack(pady=5)

# Porto selector
frame_porto = ttk.Frame(frame)
frame_porto.pack(pady=10)
ttk.Label(frame_porto, text="Porto de execución:").pack(side="left", padx=5)
entry_porto = ttk.Entry(frame_porto, width=8)
entry_porto.insert(0, "8501")
entry_porto.pack(side="left")

# Botóns de Acción
btn_iniciar = ttk.Button(frame, text="🚀 Iniciar Servidor", command=iniciar_servidor)
btn_iniciar.pack(fill="x", pady=3)

btn_abrir = ttk.Button(frame, text="🌐 Abrir no Navegador", command=abrir_navegador, state="disabled")
btn_abrir.pack(fill="x", pady=3)

btn_parar = ttk.Button(frame, text="🛑 Parar Servidor", command=parar_servidor, state="disabled")
btn_parar.pack(fill="x", pady=3)

ttk.Separator(frame, orient="horizontal").pack(fill="x", pady=10)

btn_recrear = ttk.Button(frame, text="🔄 Reinstalar / Limpar Proxecto", command=recrear_proxecto)
btn_recrear.pack(fill="x")

def ao_pechar():
    parar_servidor()
    root.destroy()

root.protocol("WM_DELETE_WINDOW", ao_pechar)

if __name__ == "__main__":
    root.mainloop()