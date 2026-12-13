#!/usr/bin/env python3
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os, json, secrets, socket, subprocess, shutil, time, urllib.request, urllib.parse, fcntl
from pathlib import Path

HOME=Path.home(); DATA=HOME/'.local/share/naldo-download-manager'
DATA.mkdir(parents=True,exist_ok=True,mode=0o700)
LOCK=open(DATA/'lock','a');
try: fcntl.flock(LOCK,fcntl.LOCK_EX|fcntl.LOCK_NB)
except BlockingIOError: raise SystemExit('O gerenciador já está aberto.')
STATE=DATA/'downloads.json'; SESSION=DATA/'session.txt'
SESSION.touch(mode=0o600,exist_ok=True)
try: records=json.loads(STATE.read_text())
except (OSError,ValueError): records={}

def save():
    tmp=DATA/'downloads.tmp'; tmp.write_text(json.dumps(records,ensure_ascii=False,indent=2)); tmp.chmod(0o600); tmp.replace(STATE)

def size(n):
    n=float(n)
    for unit in ('B','KiB','MiB','GiB','TiB'):
        if n<1024 or unit=='TiB': return f'{n:.1f} {unit}'
        n/=1024

def duration(n):
    n=int(n); return f'{n//3600:02d}:{n//60%60:02d}:{n%60:02d}'

root=tk.Tk(); root.title('Naldo Download Mais Rápido 1.7 Beta'); root.geometry('800x620'); root.minsize(800,500); root.configure(bg='#10232d')
if not shutil.which('aria2c'):
    messagebox.showerror('Dependência','Instale aria2: sudo dnf install aria2'); root.destroy(); raise SystemExit(1)
secret=secrets.token_hex(32)
with socket.socket() as sock:
    sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
# RPC restricted to loopback; no browser-origin access.
config=DATA/'rpc.conf'; config.write_text('rpc-secret='+secret+'\n'); config.chmod(0o600)
log=open(DATA/'aria2.log','w')
engine=subprocess.Popen(['aria2c','--conf-path='+str(config),'--enable-rpc=true','--rpc-listen-all=false','--rpc-allow-origin-all=false',f'--rpc-listen-port={port}','--input-file='+str(SESSION),'--save-session='+str(SESSION),'--save-session-interval=5','--max-concurrent-downloads=3','--continue=true','--auto-file-renaming=false','--allow-overwrite=false','--file-allocation=none','--follow-torrent=false','--follow-metalink=false','--check-certificate=true','--max-tries=5','--retry-wait=3','--timeout=60','--connect-timeout=20','--max-download-result=10000',f'--stop-with-process={os.getpid()}'],stdout=log,stderr=subprocess.STDOUT)

def rpc(method,*args):
    data=json.dumps({'jsonrpc':'2.0','id':'naldo','method':'aria2.'+method,'params':['token:'+secret,*args]}).encode()
    req=urllib.request.Request(f'http://127.0.0.1:{port}/jsonrpc',data,{'Content-Type':'application/json'})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=1.5) as res: r=json.load(res)
    if 'error' in r: raise RuntimeError(r['error'].get('message','Erro RPC'))
    return r['result']

style=ttk.Style(); style.theme_use('clam'); style.configure('TButton',padding=4); style.configure('Treeview',rowheight=23); style.configure('TProgressbar',background='#27a879',troughcolor='#dce7e5')
main=tk.Frame(root,bg='#10232d',padx=14,pady=8); main.pack(fill='both',expand=True)
def label(parent,text,**kw): return tk.Label(parent,text=text,bg='#10232d',fg='#d3e5e9',**kw)
# Cabeçalho gráfico, sem dependências adicionais (PNG nativo do Tk).
try:
    banner = tk.PhotoImage(file=str(Path(__file__).resolve().parent / 'naldo_banner.png'))
    tk.Label(main, image=banner, bg='#10232d', borderwidth=0, highlightthickness=0).pack(anchor='center', pady=(0,5))
except (tk.TclError, OSError):
    label(main,'NALDO DOWNLOAD MAIS RÁPIDO',font=('Sans',19,'bold')).pack(anchor='w')
label(main,'Acelerador e gerenciador de downloads • 1.7 Beta').pack(anchor='w',pady=(0,12))
url=tk.StringVar(); folder=tk.StringVar(value=str(HOME/'Downloads')); connections=tk.StringVar(value='16'); status=tk.StringVar(value='Iniciando motor de downloads...'); detail=tk.StringVar(value='Selecione um download.'); speed_info=tk.StringVar(value='Velocidade: —    Restante: —'); progress_text=tk.StringVar(value='Progresso: 0.0%'); progress=tk.DoubleVar()
line=tk.Frame(main,bg='#10232d'); line.pack(fill='x',pady=4)
label(line,'Link:').pack(side='left'); entry=ttk.Entry(line,textvariable=url); entry.pack(side='left',fill='x',expand=True,padx=8)
def paste():
    try: url.set(root.clipboard_get().strip())
    except tk.TclError: messagebox.showwarning('Aviso','Copie um link primeiro.')
ttk.Button(line,text='Colar link',command=paste).pack(side='left')
line=tk.Frame(main,bg='#10232d'); line.pack(fill='x',pady=4)
label(line,'Salvar em:').pack(side='left'); ttk.Entry(line,textvariable=folder).pack(side='left',fill='x',expand=True,padx=8)
def choose():
    p=filedialog.askdirectory(initialdir=folder.get() if Path(folder.get()).is_dir() else str(HOME));
    if p: folder.set(p)
ttk.Button(line,text='Procurar',command=choose).pack(side='left'); label(line,'Conexões:').pack(side='left',padx=(12,4)); ttk.Combobox(line,textvariable=connections,values=('1','2','4','8','16'),state='readonly',width=4).pack(side='left')


def verificar_link(link):
    req = urllib.request.Request(
        link,
        headers={
            'User-Agent': 'Mozilla/5.0',
            'Range': 'bytes=0-4095',
            'Accept-Encoding': 'identity'
        }
    )

    with urllib.request.urlopen(req, timeout=15) as resposta:
        tipo = resposta.headers.get_content_type()
        endereco = resposta.geturl()
        nome = resposta.headers.get_filename()
        amostra = resposta.read(4096).lstrip().lower()

        if (
            tipo in ('text/html', 'application/xhtml+xml')
            or amostra.startswith(b'<!doctype html')
            or amostra.startswith(b'<html')
        ):
            raise ValueError(
                'Este link abre uma pagina da internet. '
                'Copie o endereco direto do arquivo.'
            )

        if not nome:
            nome = urllib.parse.unquote(
                urllib.parse.urlsplit(
                    endereco
                ).path.rsplit('/', 1)[-1]
            )

        return endereco, nome

def enqueue(link):
    link=link.strip(); parsed=urllib.parse.urlsplit(link)
    if parsed.scheme not in ('http','https') or not parsed.hostname or parsed.username or parsed.password: raise ValueError('Cole um link HTTP ou HTTPS válido, sem credenciais embutidas.')
    if any(c in link for c in '\r\n\x00'): raise ValueError('Link inválido.')
    dest=Path(folder.get()).expanduser().resolve(); dest.mkdir(parents=True,exist_ok=True)
    link,name=verificar_link(link); name=Path(name).name.strip().replace('\\','_'); name=''.join(c for c in name if ord(c)>=32 and ord(c)!=127)
    if name in ('','.','..'): name='download-'+secrets.token_hex(4)
    name=name[:180]; base=Path(name); i=1
    used={r.get('path') for r in records.values()}
    while os.path.lexists(dest/name) or os.path.lexists(dest/(name+'.aria2')) or str(dest/name) in used:
        name=f'{base.stem}-{i}{base.suffix}'; i+=1
    gid=rpc('addUri',[link],{'dir':str(dest),'out':name,'split':connections.get(),'max-connection-per-server':connections.get(),'min-split-size':'1M'})
    records[gid]={'name':name,'path':str(dest/name),'state':'waiting','done':0,'total':0,'speed':0,'error':''}; save(); status.set('Download adicionado.'); return gid

def add():
    try:
        gid=enqueue(url.get()); url.set(''); poll_once()
        if tree.exists(gid): tree.selection_set(gid); show_detail()
    except Exception as e: messagebox.showerror('Não foi possível adicionar',str(e))
addbtn=ttk.Button(main,text='ADICIONAR DOWNLOAD',command=add,state='disabled'); addbtn.pack(fill='x',pady=7)
frame=ttk.Frame(main); frame.pack(fill='x',pady=4)
cols=('name','state','progress','size','speed','eta'); tree=ttk.Treeview(frame,columns=cols,show='headings',selectmode='browse',height=3)
for c,t,w in zip(cols,('Arquivo','Situação','Progresso','Tamanho','Velocidade','Restante'),(210,95,80,90,95,80)):
    tree.heading(c,text=t); tree.column(c,width=w,minwidth=65,stretch=c=='name')
scroll=ttk.Scrollbar(frame,orient='vertical',command=tree.yview); tree.configure(yscrollcommand=scroll.set); scroll.pack(side='right',fill='y'); tree.pack(side='left',fill='both',expand=True)
# Painel visual do download selecionado
panel = tk.Frame(main, bg='#10232d')
panel.pack(fill='x', pady=(6,4))
label(panel, 'Andamento do download selecionado', font=('Sans', 10, 'bold')).pack(anchor='w')
ttk.Progressbar(panel, variable=progress, maximum=100).pack(fill='x', pady=(4,2))
tk.Label(panel, textvariable=progress_text, bg='#10232d', fg='white', anchor='w').pack(fill='x')
tk.Label(panel, textvariable=speed_info, bg='#10232d', fg='#d3e5e9', anchor='w').pack(fill='x')
tk.Label(panel, textvariable=detail, bg='#10232d', fg='#d3e5e9', anchor='w').pack(fill='x', pady=(0,2))

buttons=tk.Frame(main,bg='#10232d'); buttons.pack(fill='x',pady=4)
labels={'active':'Baixando','waiting':'Na fila','paused':'Pausado','complete':'Concluído','error':'Erro','removed':'Cancelado','unknown':'Interrompido'}
def selected():
    s=tree.selection(); return s[0] if s else None


def action(method):
    gid = selected()
    if not gid or gid not in records:
        return

    r = records[gid]
    state = r.get('state')

    try:
        if method == 'remove':

            if state in ('complete', 'error', 'removed', 'unknown'):
                try:
                    rpc('removeDownloadResult', gid)
                except Exception:
                    try:
                        rpc('tellStatus', gid)
                    except Exception:
                        pass
                    else:
                        raise

                records.pop(gid, None)

                if tree.exists(gid):
                    tree.delete(gid)

                save()
                progress.set(0)
                progress_text.set('Progresso: 0.0%')
                speed_info.set('Velocidade: —    Restante: —')
                detail.set('Selecione um download.')
                draw()
                return

            if not messagebox.askyesno(
                'Cancelar',
                'Cancelar este download?'
            ):
                return

        elif method == 'pause' and state not in ('active', 'waiting'):
            return

        elif method == 'unpause' and state != 'paused':
            return

        rpc(method, gid)
        poll_once()

    except Exception as e:
        messagebox.showwarning('Download', str(e))

def open_folder():
    gid=selected(); path=Path(records[gid]['path']).parent if gid else Path(folder.get()).expanduser()
    if path.is_dir(): subprocess.Popen(['xdg-open',str(path)])

def info():
    gid=selected()
    if gid: messagebox.showinfo('Detalhes',records[gid]['path']+'\n'+records[gid].get('error',''))
for t,cmd in [('Pausar',lambda:action('pause')),('Continuar',lambda:action('unpause')),('Cancelar',lambda:action('remove')),('Abrir pasta',open_folder),('Detalhes',info)]: ttk.Button(buttons,text=t,command=cmd).pack(side='left',padx=(0,5))
tk.Label(main,textvariable=status,bg='#10232d',fg='#d3e5e9',anchor='w').pack(fill='x', pady=(2,0))
label(main,'Desenvolvido por Naldo Silva © 2026 — Todos os direitos reservados.',font=('Sans',9)).pack(anchor='w',pady=(5,0))

def draw():
    current = selected()
    first_gid = None
    for gid,r in records.items():
        if first_gid is None:
            first_gid = gid
        done,total,speed=(r.get(k,0) for k in ('done','total','speed'))
        pct=100*done/total if total else (100 if r['state']=='complete' else 0)
        vals=(r['name'],labels.get(r['state'],r['state']),f'{pct:.1f}%' if total or r['state']=='complete' else '—',size(total) if total else '—',size(speed)+'/s' if speed else '—',duration(max(0,total-done)/speed) if speed and total else '—')
        if tree.exists(gid):
            tree.item(gid, values=vals)
        else:
            tree.insert('', 'end', iid=gid, values=vals)
    for iid in tree.get_children():
        if iid not in records:
            tree.delete(iid)
    if current and tree.exists(current):
        tree.selection_set(current)
    elif first_gid and tree.exists(first_gid):
        tree.selection_set(first_gid)
    show_detail()

def show_detail(event=None):
    gid=selected()
    if not gid:
        progress.set(0)
        progress_text.set('Progresso: 0.0%')
        speed_info.set('Velocidade: —    Restante: —')
        detail.set('Selecione um download.')
        return
    r=records[gid]
    total=r.get('total',0)
    done=r.get('done',0)
    pct=100*done/total if total else (100 if r['state']=='complete' else 0)
    speed=r.get('speed',0)
    eta=duration(max(0,total-done)/speed) if speed and total else '—'
    progress.set(pct)
    progress_text.set(f'Progresso: {pct:.1f}%')
    speed_info.set(f"Velocidade: {size(speed)+'/s' if speed else '—'}    Restante: {eta}")
    speed_info.set(speed_info.get()+'    '+texto_cronometro(r))
    extra=(' • '+r.get('error','')) if r.get('error') else ''
    detail.set(f"{r.get('name','download')} • {labels.get(r['state'],r['state'])} • {size(done)} / {size(total) if total else '?'}{extra}")
tree.bind('<<TreeviewSelect>>',show_detail)


relogios = {}

def atualizar_cronometro(gid, r, estado, velocidade):
    agora = time.monotonic()
    anterior = relogios.get(gid)

    if anterior and anterior[1] == 'active':
        r['tempo_download'] = (
            r.get('tempo_download', 0)
            + max(0, agora - anterior[0])
        )

    if estado == 'active':
        r.setdefault('tempo_download', 0)
        r['velocidade_maxima'] = max(
            r.get('velocidade_maxima', 0),
            velocidade
        )

    relogios[gid] = (agora, estado)

def texto_cronometro(r):
    if 'tempo_download' not in r:
        return 'Tempo: —'

    segundos = r['tempo_download']
    tempo = duration(segundos)

    titulo = (
        'Tempo total' if r.get('state') == 'complete'
        else 'Tempo decorrido'
    )

    media = (
        r.get('done', 0) / segundos
        if segundos > 0 else 0
    )

    return (
        f'{titulo}: {tempo}'
        f'    Média: {size(media)}/s'
        f'    Máxima: {size(r.get("velocidade_maxima", 0))}/s'
    )

def poll_once():
    keys=['gid','status','totalLength','completedLength','downloadSpeed','files','errorMessage']
    rows=rpc('tellActive',keys)+rpc('tellWaiting',0,10000,keys)+rpc('tellStopped',0,10000,keys)
    seen=set()
    for a in rows:
        gid=a['gid']; seen.add(gid); path=(a.get('files') or [{}])[0].get('path',''); r=records.setdefault(gid,{'name':Path(path).name or gid,'path':path})
        atualizar_cronometro(gid,r,a['status'],int(a.get('downloadSpeed',0)))
        r.update(state=a['status'],done=int(a.get('completedLength',0)),total=int(a.get('totalLength',0)),speed=int(a.get('downloadSpeed',0)),error=a.get('errorMessage',''))
    for gid,r in records.items():
        if gid not in seen and r['state'] in ('active','waiting','paused'): r.update(state='unknown',speed=0)
    save(); draw(); status.set('Motor conectado • '+size(sum(r.get('speed',0) for r in records.values()))+'/s total'); addbtn.configure(state='normal')

def poll():
    try: poll_once()
    except Exception:
        addbtn.configure(state='disabled'); status.set('Conectando ao aria2...' if engine.poll() is None else 'Motor encerrado. Consulte '+str(DATA/'aria2.log'))
    root.after(1000,poll)

def context(event):
    w=event.widget; m=tk.Menu(w,tearoff=0)
    for t,v in [('Recortar','<<Cut>>'),('Copiar','<<Copy>>'),('Colar','<<Paste>>')]: m.add_command(label=t,command=lambda v=v:w.event_generate(v))
    m.add_command(label='Selecionar tudo',command=lambda:w.select_range(0,'end'))
    try: m.tk_popup(event.x_root,event.y_root)
    finally: m.grab_release()
    return 'break'
root.bind_class('TEntry','<Button-3>',context)

def limpar_concluidos():
    try:
        rows=rpc('tellStopped',0,10000,['gid','status'])
        live={a['gid'] for a in rows if a['status'] in ('complete','error','removed')}
        for gid,r in list(records.items()):
            if r.get('state') not in ('complete','error','removed'): continue
            if gid in live: rpc('removeDownloadResult',gid)
            records.pop(gid,None)
            if tree.exists(gid): tree.delete(gid)
        save(); draw()
    except Exception as e: messagebox.showwarning('Limpar lista',str(e))

ttk.Button(buttons,text='Limpar lista',command=limpar_concluidos).pack(side='left',padx=(0,5))

def menu_lista(event):
    menu = tk.Menu(tree, tearoff=0)
    menu.add_command(
        label='Limpar downloads concluidos',
        command=limpar_concluidos
    )
    try:
        menu.tk_popup(event.x_root, event.y_root)
    finally:
        menu.grab_release()

tree.bind('<Button-3>', menu_lista)

INBOX=DATA/'browser-inbox'
INBOX.mkdir(mode=0o700,exist_ok=True)
INBOX.chmod(0o700)
def browser_poll():
    for req in sorted(INBOX.glob('*.request'))[:1]:
        work=req.with_suffix('.working')
        try:
            if time.time()-req.stat().st_mtime>60:
                req.unlink(); continue
            req.rename(work)
        except OSError: continue
        result={'ok':False}
        try:
            data=json.loads(work.read_text())
            if addbtn.cget('state')=='disabled':
                raise RuntimeError('Motor indisponível; mantenha o download no Firefox.')
            gid=enqueue(data['url'])
            result={'ok':True,'gid':gid}
        except Exception as e: result={'ok':False,'error':str(e)}
        finally:
            # Confirmação antes de qualquer atualização visual.
            reply=work.with_suffix('.response'); tmp=reply.with_suffix('.tmp')
            tmp.write_text(json.dumps(result)); tmp.chmod(0o600); tmp.replace(reply)
            work.unlink(missing_ok=True)
        if result['ok']:
            try:
                poll_once(); tree.selection_set(result['gid']); show_detail(); root.deiconify(); root.lift()
            except Exception: pass
    root.after(300,browser_poll)


def close():
    if any(r['state'] in ('active','waiting') for r in records.values()) and not messagebox.askyesno('Sair','Salvar a fila e encerrar os downloads ativos? Eles poderão ser retomados ao reabrir.'): return
    try: rpc('saveSession'); rpc('shutdown')
    except Exception: engine.terminate()
    root.destroy()
root.protocol('WM_DELETE_WINDOW',close); draw(); root.update_idletasks()
root.geometry(f'800x{max(620, root.winfo_reqheight())}')
root.resizable(False, False)
root.after(400,poll)

def receber_navegador():
    pasta = DATA / 'navegador'
    pasta.mkdir(mode=0o700, exist_ok=True)

    for arquivo in pasta.glob('*.pedido'):
        try:
            pedido = json.loads(arquivo.read_text())
            arquivo.unlink()

            if time.time() > pedido['prazo']:
                continue

            anteriores = set(records)
            url.set(pedido['url'])
            add()

            aceito = bool(set(records) - anteriores)
            resposta = pasta / (arquivo.stem + '.resposta')
            resposta.write_text(json.dumps({'ok': aceito}))

        except Exception:
            pass

    root.after(500, receber_navegador)


root.after(1500, receber_navegador)
root.after(1500,browser_poll)

def janela_compacta():
    root.attributes('-fullscreen', False)
    root.attributes('-zoomed', False)
    root.update_idletasks()

    largura = 760
    altura = 610

    x = (root.winfo_screenwidth() - largura) // 2
    y = max(0, (root.winfo_screenheight() - altura) // 2)

    root.resizable(False, False)
    root.minsize(largura, altura)
    root.maxsize(largura, altura)
    root.geometry(f'{largura}x{altura}+{x}+{y}')

root.after(100, janela_compacta)


def tamanho_final():
    root.attributes('-fullscreen', False)
    root.attributes('-zoomed', False)

    for w in main.winfo_children():
        if isinstance(w, tk.Label) and w.cget('image'):
            imagem = tk.PhotoImage(
                file=str(Path(__file__).parent / 'naldo_banner.png')
            )
            fator = max(1, (imagem.width()+359)//360)
            w.imagem_compacta = imagem.subsample(fator)
            w.configure(image=w.imagem_compacta)

    root.update_idletasks()
    largura, altura = 760, 610
    x = (root.winfo_screenwidth()-largura)//2
    root.resizable(False, False)
    root.minsize(largura, altura)
    root.maxsize(largura, altura)
    root.geometry(f'{largura}x{altura}+{x}+25')

root.after(300, tamanho_final)


def bloquear_tamanho():
    root.resizable(False, False)
    root.minsize(760, 610)
    root.maxsize(760, 610)
    root.geometry('760x610')

root.after(600, bloquear_tamanho)

def donate_pix():
    win = tk.Toplevel(root)
    win.title("Apoie este projeto")
    win.geometry("440x550")
    win.configure(bg="#111827")
    win.resizable(False, False)

    key = 'ebbd9a11-7173-408f-901e-5b467f0c8412'
    pix = '00020126580014br.gov.bcb.pix0136ebbd9a11-7173-408f-901e-5b467f0c84125204000053039865802BR5918JOSINALDO DA SILVA6015FRANCO DA ROCHA62070503***63049F45'

    def copy(value):
        win.clipboard_clear()
        win.clipboard_append(value)
        win.update()
        status.config(text="Copiado com sucesso!")

    tk.Label(win, text="Apoie este projeto",
        font=("Sans", 21, "bold"),
        bg="#111827", fg="#34d399").pack(pady=15)

    tk.Label(win,
        text="Gostou do Naldo Download Mais Rápido?\n"
             "Apoie o desenvolvimento com\n"
             "uma doacao de qualquer valor.",
        font=("Sans", 12),
        bg="#111827", fg="white").pack(pady=8)

    try:
        import qrcode
        qr = qrcode.QRCode(box_size=4, border=4)
        qr.add_data(pix)
        qr.make(fit=True)
        matrix = qr.get_matrix()
        size = len(matrix) * 4
        img = tk.PhotoImage(width=size, height=size)
        img.put("white", to=(0, 0, size, size))

        for y, line in enumerate(matrix):
            for x, dark in enumerate(line):
                if dark:
                    img.put("black", to=(
                        x*4, y*4, x*4+4, y*4+4))

        picture = tk.Label(win, image=img,
                           bg="#111827")
        picture.image = img
        picture.pack(pady=8)
    except Exception:
        tk.Label(win, text="Doacao via Pix",
            bg="#111827", fg="white").pack()

    tk.Label(win, text="Josinaldo da Silva",
        bg="#111827", fg="white",
        font=("Sans", 12, "bold")).pack(pady=4)

    ttk.Button(win, text="Copiar chave Pix",
        command=lambda: copy(key)).pack(
        fill="x", padx=30, pady=4)

    ttk.Button(win, text="Pix Copia e Cola",
        command=lambda: copy(pix)).pack(
        fill="x", padx=30, pady=4)

    status = tk.Label(win,
        text="Obrigado pelo seu apoio!",
        bg="#111827", fg="#34d399")
    status.pack(pady=8)

    ttk.Button(win, text="Fechar",
        command=win.destroy).pack()

    def _naldo_adicionar_suporte(janela):
        import tkinter as tk
        from tkinter import ttk, messagebox
        import webbrowser
        import urllib.parse
        import platform

        email = "josinaldosilva178@gmail.com"

        if getattr(janela, "_naldo_suporte", False):
            return

        filhos = janela.winfo_children()

        if any(c.winfo_manager() == "grid" for c in filhos):
            messagebox.showwarning(
                "Suporte", "Layout precisa de ajuste individual.",
                parent=janela
            )
            return

        janela._naldo_suporte = True
        fundo = janela.cget("bg")
        verde = "#39d3ae"

        fechar = next(
            (c for c in filhos
             if isinstance(c, (tk.Button, ttk.Button))
             and str(c.cget("text")).lower().strip() == "fechar"
             and c.winfo_manager() == "pack"),
            None
        )

        painel = tk.Frame(janela, bg=fundo)

        opcoes = dict(fill="x", padx=28, pady=6)

        if fechar is not None:
            opcoes["before"] = fechar

        painel.pack(**opcoes)

        tk.Frame(
            painel, bg="#394b58", height=1
        ).pack(fill="x", pady=5)

        tk.Label(
            painel, text="Suporte e melhorias",
            font=("Sans", 15, "bold"),
            bg=fundo, fg=verde
        ).pack(pady=4)

        tk.Label(
            painel,
            text="Encontrou algum erro ou tem uma sugestão?\n"
                 "Ajude a melhorar nossos aplicativos.",
            bg=fundo, fg="white",
            font=("Sans", 10),
            wraplength=350
        ).pack(pady=4)

        tk.Label(
            painel, text=email,
            bg=fundo, fg="#8dd9ff",
            font=("Sans", 10, "bold")
        ).pack(pady=4)

        def copiar():
            janela.clipboard_clear()
            janela.clipboard_append(email)
            janela.update_idletasks()
            aviso.config(text="E-mail copiado!")

        def enviar():
            assunto = "Suporte - " + 'Naldo Download Mais Rápido' + " " + '1.7 Beta'

            corpo = (
                "Olá, Naldo!\n\n"
                "Aplicativo: " + 'Naldo Download Mais Rápido' + "\n"
                "Versão: " + '1.7 Beta' + "\n"
                "Sistema: " + platform.system() + "\n\n"
                "Descrição do erro:\n\n"
                "Sugestão de melhoria:\n\n"
            )

            link = "mailto:" + email + "?" + urllib.parse.urlencode(
                {"subject": assunto, "body": corpo},
                quote_via=urllib.parse.quote
            )

            if not webbrowser.open(link):
                messagebox.showinfo(
                    "Contato", email, parent=janela
                )

        tk.Button(
            painel, text="Copiar e-mail",
            command=copiar, bg="#dadbd5",
            fg="#161616", font=("Sans", 10, "bold"),
            cursor="hand2"
        ).pack(fill="x", pady=3, ipady=4)

        tk.Button(
            painel, text="Relatar erros ou sugerir melhorias",
            command=enviar, bg="#dadbd5",
            fg="#161616", font=("Sans", 10, "bold"),
            cursor="hand2"
        ).pack(fill="x", pady=3, ipady=4)

        aviso = tk.Label(
            painel, text="Sua opinião é importante!",
            bg=fundo, fg=verde, font=("Sans", 9)
        )
        aviso.pack(pady=4)

        janela.update_idletasks()
        largura = max(janela.winfo_width(), janela.winfo_reqwidth())
        altura = max(janela.winfo_height(), janela.winfo_reqheight())
        janela.geometry(f"{largura}x{altura}")

    _naldo_adicionar_suporte(win)


ttk.Button(
    main,
    text="Apoie este projeto - Pix",
    command=donate_pix
).pack(anchor="center", pady=3)



def botao_coracao_pix():
    botao = tk.Button(
        main,
        text="♥",
        font=("Sans", 18, "bold"),
        fg="#ff4545",
        bg="#263944",
        activeforeground="#ff4545",
        activebackground="#374955",
        relief="solid",
        bd=1,
        cursor="hand2",
        command=donate_pix
    )
    botao.place(
        relx=1.0,
        x=-5,
        y=5,
        anchor="ne",
        width=34,
        height=34
    )
    botao.lift()

root.after(1200, botao_coracao_pix)

try: root.mainloop()
finally:
    if engine.poll() is None:
        try: engine.wait(timeout=10)
        except subprocess.TimeoutExpired: engine.terminate()
    log.close()
