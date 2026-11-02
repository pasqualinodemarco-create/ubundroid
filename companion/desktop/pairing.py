import os
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk
from bridge import Bridge, VERSION, lan_address

root = tk.Tk(className='UBUNDROIDCompanion')
root.title('UBUNDROID ' + VERSION + ' — Associazione app (prototipo)')
root.geometry('850x720')
root.minsize(700, 650)
root.configure(background='#32182c')
requests = queue.Queue()
closed = threading.Event()
pending = []

def approve(name, address):
    event, answer = threading.Event(), []
    requests.put((name, address, event, answer))
    pending.append(event)
    event.wait(30)
    return bool(answer and answer[0] and not closed.is_set())

def poll():
    try:
        name, address, event, answer = requests.get_nowait()
        if not event.is_set():
            answer.append(messagebox.askyesno('Consenti associazione',
                f'Vuoi associare {name} ({address})?\nAccetta solo se hai appena avviato l’associazione sul tuo telefono.'))
            event.set()
            status.set('Conferma inviata. Verifica l’esito sul telefono.')
    except queue.Empty:
        pass
    if not closed.is_set():
        root.after(150, poll)

frame = ttk.Frame(root, padding=20)
frame.pack(fill='both', expand=True, padx=16, pady=16)
brand = ttk.Frame(frame)
brand.pack(fill='x')
ttk.Label(brand, text='UBUNDROID', font=('Sans', 24, 'bold')).pack(side='left')
ttk.Label(brand, text=VERSION, font=('Sans', 10)).pack(side='left', padx=10, anchor='s')
ttk.Label(frame, text='Associa l’app Android • Prototipo separato dalla beta28', font=('Sans', 14, 'bold')).pack(anchor='w', pady=16)
ttk.Label(frame, text='Telefono e PC sulla stessa rete locale. Il PC può usare Ethernet.\nNon servono Internet, Debug USB o Debug Wi-Fi.\nQuesta prova verifica l’associazione: gestione file e schermo arriveranno dopo.', justify='left').pack(anchor='w')
row = ttk.Frame(frame)
row.pack(fill='x', pady=12)
ttk.Label(row, text='Indirizzo locale del PC:').pack(side='left')
host = tk.StringVar(value=lan_address())
ttk.Entry(row, textvariable=host, width=20).pack(side='left', padx=8)
status = tk.StringVar(value='Crea un invito. È valido per 5 minuti e per una sola associazione.')
link = tk.Text(frame, height=4, wrap='word')
link.pack(fill='x', pady=8)
qr = ttk.Label(frame)
qr.pack(pady=8)

def generate():
    try:
        invitation = bridge.new_invite(host.get().strip())
        link.configure(state='normal')
        link.delete('1.0', 'end')
        link.insert('1.0', invitation)
        link.configure(state='disabled')
        import qrcode
        from PIL import ImageTk
        code = qrcode.QRCode(box_size=4, border=4)
        code.add_data(invitation)
        code.make(fit=True)
        image = code.make_image().convert('RGB')
        qr.photo = ImageTk.PhotoImage(image)
        qr.configure(image=qr.photo)
        status.set('Invito pronto: copia il link nell’app o apri il QR con un lettore che supporti i link UBUNDROID.')
    except ImportError:
        status.set('Invito pronto da copiare nell’app. Per il QR installa python3-qrcode e python3-pil.imagetk.')
    except Exception as exc:
        messagebox.showerror('Invito non disponibile', str(exc))

def copy():
    invitation = link.get('1.0', 'end').strip()
    if invitation:
        root.clipboard_clear()
        root.clipboard_append(invitation)

def revoke():
    if messagebox.askyesno('Revoca associazioni', 'Revocare tutti i telefoni associati a questo prototipo?'):
        bridge.revoke_all()
        status.set('Associazioni revocate. Crea un nuovo invito per associare un telefono.')

def close():
    closed.set()
    for event in pending:
        event.set()
    root.destroy()
    threading.Thread(target=bridge.close, daemon=True).start()

buttons = ttk.Frame(frame)
buttons.pack(fill='x', pady=10)
ttk.Button(buttons, text='Crea nuovo invito', command=generate).pack(side='left')
ttk.Button(buttons, text='Copia invito', command=copy).pack(side='left', padx=8)
ttk.Button(buttons, text='Revoca telefoni', command=revoke).pack(side='left')
ttk.Label(frame, textvariable=status, wraplength=720).pack(anchor='w', pady=10)
ttk.Label(frame, text='Sul telefono: apri l’app → incolla l’invito → Associa.\nConferma sul PC entro 30 secondi. Per le volte successive premi Verifica connessione nell’app.\nSe cambia l’indirizzo del PC puoi aggiornarlo nell’app senza associare di nuovo.', justify='left').pack(anchor='w')
try:
    directory = Path(os.environ.get('XDG_CONFIG_HOME', Path.home() / '.config')) / 'ubundroid-companion'
    bridge = Bridge(directory, approve)
except Exception as exc:
    messagebox.showerror('Servizio non avviato', str(exc))
    root.destroy()
    raise SystemExit(1)
root.protocol('WM_DELETE_WINDOW', close)
root.after(150, poll)
root.mainloop()
