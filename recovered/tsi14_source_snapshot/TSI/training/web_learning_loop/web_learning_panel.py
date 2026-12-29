"""Small local source selection and training controls; standard library GUI."""
from pathlib import Path
import json,sys,subprocess,os,urllib.parse,textwrap
import tkinter as tk
from tkinter import ttk,messagebox
P=Path(__file__).resolve().parent
class Panel:
    def __init__(self,root):
        self.root=root;self.process=None;self.items=[]
        self.cfg=json.loads((P/'config.json').read_text(encoding='utf-8'))
        root.title('TSI — kontrola nauki');root.geometry('760x700');root.minsize(700,650)
        frame=ttk.Frame(root,padding=12);frame.pack(fill='both',expand=True)
        ttk.Label(frame,text='TSI · nauka i pamięć',font=('Segoe UI',17,'bold')).pack(anchor='w')
        ttk.Label(frame,text='Zaznacz materiał. Zapisz ustawienia. Uruchom naukę.').pack(anchor='w',pady=(3,6))
        self.internet=tk.BooleanVar(value=self.cfg.get('internet_enabled',True))
        ttk.Checkbutton(frame,text='Internet — polska Wikipedia',variable=self.internet).pack(anchor='w')
        ttk.Label(frame,text='Odznaczenie wyłącza nowe uczenie z danego źródła. Poznana pamięć jest utrwalana.').pack(anchor='w',pady=5)
        box=ttk.LabelFrame(frame,text='Tematy / źródła do pobierania',padding=6);box.pack(fill='x',pady=5)
        canvas=tk.Canvas(box,highlightthickness=0,height=120);scroll=ttk.Scrollbar(box,orient='vertical',command=canvas.yview)
        self.list=ttk.Frame(canvas);self.list.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
        topic_window=canvas.create_window((0,0),window=self.list,anchor='nw');canvas.configure(yscrollcommand=scroll.set)
        canvas.bind('<Configure>',lambda e:canvas.itemconfigure(topic_window,width=e.width))
        for column in range(3):self.list.columnconfigure(column,weight=1,uniform='topics')
        canvas.pack(side='left',fill='both',expand=True);scroll.pack(side='right',fill='y')
        selected=set(self.cfg['topics'])
        for topic in self.cfg.get('available_topics',self.cfg['topics']):self.add_item(topic,topic in selected)
        row=ttk.Frame(frame);row.pack(fill='x',pady=4)
        self.new=ttk.Entry(row);self.new.pack(side='left',fill='x',expand=True)
        ttk.Button(row,text='Dodaj temat lub link Wikipedii',command=self.add).pack(side='left',padx=(6,0))
        options=ttk.Frame(frame);options.pack(fill='x',pady=6)
        ttk.Label(options,text='Maks. rund:').grid(row=0,column=0,sticky='w')
        self.cycles=tk.IntVar(value=self.cfg.get('max_cycles',20));ttk.Spinbox(options,from_=1,to=200,textvariable=self.cycles,width=7).grid(row=0,column=1,padx=8)
        ttk.Label(options,text='Maks. godzin:').grid(row=0,column=2,sticky='w')
        self.hours=tk.DoubleVar(value=self.cfg.get('max_hours',2));ttk.Spinbox(options,from_=.25,to=24,increment=.25,textvariable=self.hours,width=7).grid(row=0,column=3,padx=8)
        ttk.Label(options,text='Nowe artykuły na rundę:').grid(row=1,column=0,sticky='w',pady=5)
        self.pages=tk.IntVar(value=self.cfg.get('new_pages_per_cycle',2));ttk.Spinbox(options,from_=1,to=5,textvariable=self.pages,width=7).grid(row=1,column=1,padx=8)
        buttons=ttk.Frame(frame);buttons.pack(fill='x',pady=8)
        ttk.Button(buttons,text='Zapisz ustawienia',command=self.save).pack(side='left')
        ttk.Button(buttons,text='▶ Uruchom naukę',command=self.start).pack(side='left',padx=8)
        ttk.Button(buttons,text='■ Zatrzymaj',command=self.stop).pack(side='left')
        ttk.Button(buttons,text='↶ Cofnij o 2',command=self.rollback).pack(side='left',padx=8)
        ttk.Button(buttons,text='Wyniki i kopie wag',command=lambda:os.startfile(str(P))).pack(side='right')
        self.status=tk.Label(frame,text='Gotowe',anchor='w',font=('Segoe UI',10,'bold'),wraplength=710,justify='left');self.status.pack(fill='x',pady=5)
        reply_box=ttk.LabelFrame(frame,text='TSI — nauczyłem się / moje odpowiedzi',padding=6);reply_box.pack(fill='x',pady=6)
        self.replies=tk.Text(reply_box,height=4,wrap='word',font=('Segoe UI',10),state='disabled')
        reply_scroll=ttk.Scrollbar(reply_box,orient='vertical',command=self.replies.yview);self.replies.configure(yscrollcommand=reply_scroll.set)
        self.replies.pack(side='left',fill='both',expand=True);reply_scroll.pack(side='right',fill='y');self.reply_signature=None
        ttk.Label(frame,text='Zielony: polepszenie · czerwony: cofnięcie · żółty: powtórki. Wynik dotyczy ćwiczeń.\nUstawienia obowiązują od następnego startu. Nowe wagi nie podmieniają panelu rozmowy.',wraplength=710,justify='left').pack(anchor='w')
        self.poll()
    def add_item(self,title,selected=True):
        index=len(self.items);var=tk.BooleanVar(value=selected)
        ttk.Checkbutton(self.list,text=textwrap.fill(title,width=27,break_long_words=False,break_on_hyphens=False),variable=var).grid(row=index//3,column=index%3,sticky='nw',padx=(0,8),pady=3)
        self.items.append((title,var))
    def add(self):
        text=self.new.get().strip()
        if text.startswith(('http://','https://')):
            u=urllib.parse.urlparse(text)
            if u.scheme!='https' or u.hostname!='pl.wikipedia.org' or not u.path.startswith('/wiki/'):
                messagebox.showerror('Źródło','Podaj temat lub link https://pl.wikipedia.org/wiki/...');return
            text=urllib.parse.unquote(u.path[len('/wiki/'):]).replace('_',' ')
        if not text or len(text)>150:return
        if text not in [t for t,v in self.items]:self.add_item(text)
        self.new.delete(0,'end')
    def save(self,notify=True):
        try:
            cycles=int(self.cycles.get());hours=float(self.hours.get());pages=int(self.pages.get())
            if not (1<=cycles<=200 and .25<=hours<=24 and 1<=pages<=5):raise ValueError()
        except (ValueError,tk.TclError):messagebox.showerror('Ustawienia','Rundy: 1–200, godziny: 0,25–24, artykuły: 1–5.');return False
        selected=[t for t,v in self.items if v.get()]
        if self.internet.get() and not selected:messagebox.showerror('Źródła','Zaznacz temat albo wyłącz internet, aby wykonywać same powtórki.');return False
        self.cfg.update(topics=selected,available_topics=[t for t,v in self.items],internet_enabled=self.internet.get(),max_cycles=cycles,max_hours=hours,new_pages_per_cycle=pages)
        temp=P/'config.tmp';temp.write_text(json.dumps(self.cfg,ensure_ascii=False,indent=2),encoding='utf-8');temp.replace(P/'config.json')
        if notify:self.status.configure(text='Ustawienia zapisane.',fg='#245c32')
        return True
    def start(self):
        if self.process and self.process.poll() is None:messagebox.showinfo('Nauka','Ta pętla już działa.');return
        if not self.save(False):return
        self.process=subprocess.Popen([sys.executable,'-X','utf8','-B',str(P/'web_learning_loop.py')],cwd=P,creationflags=subprocess.CREATE_NEW_CONSOLE)
        self.status.configure(text='Uruchomiono naukę. Postęp w kolorowym oknie.',fg='#245c32')
    def stop(self):
        (P/'STOP').write_text('STOP',encoding='utf-8');self.status.configure(text='Zatrzymywanie po bezpiecznym etapie; wagi zostaną zachowane.',fg='#936000')
    def rollback(self):
        from learning_versions import request_rollback
        try:
            result=request_rollback(P,2)
            message='Zatrzymywanie nauki; potem cofnięcie o 2 zaakceptowane wersje.' if result.get('queued') else 'Cofnięto wagi i pamięć o 2 zaakceptowane wersje.'
            self.status.configure(text=message,fg='#936000')
        except (OSError,ValueError) as e:messagebox.showinfo('Cofnięcie',str(e))
    def poll(self):
        try:
            s=json.loads((P/'status.json').read_text(encoding='utf-8'))
            if s.get('rolled_back'):
                self.status.configure(text=f'Cofnięto o {s["steps"]} wersje. Przywrócone przykłady: {s["mastered_teaching_rows"]}. Możesz wznowić naukę.',fg='#936000')
                self.root.after(2000,self.poll);return
            if s['accepted'] and s['retained_score']<s['before_score']-1e-8:label,color='POLEPSZENIE','#176b31'
            elif not s['accepted']:label,color='POGORSZENIE — COFNIĘTO','#ad2424'
            else:label,color='BEZ ZMIANY','#936000'
            self.status.configure(text=f'{label} · runda {s["cycle"]}\nBłąd: {s["before_score"]:.3f} → {s["observed_score"]:.3f} · zachowany: {s["retained_score"]:.3f}\nOpanowane przykłady: {s["mastered_teaching_rows"]} · powtórki: {s["repair_steps"]}',fg=color)
            text=s.get('reply_message','Po kolejnej rundzie pojawią się rzeczywiste odpowiedzi TSI.')
            for example in s.get('reply_examples',[]):text+='\n\nPytanie: '+example['prompt']+'\nTSI: '+example['generated']
            if text!=self.reply_signature:
                self.replies.configure(state='normal');self.replies.delete('1.0','end');self.replies.insert('1.0',text);self.replies.configure(state='disabled');self.reply_signature=text
        except (OSError,ValueError,KeyError):pass
        self.root.after(2000,self.poll)
if __name__=='__main__':
    root=tk.Tk()
    if '--check' in sys.argv:root.withdraw()
    app=Panel(root)
    if '--check' in sys.argv:root.update();print('Panel initialized; controls: '+str(len(app.items)));root.destroy()
    else:root.mainloop()
