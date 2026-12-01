import streamlit as st, sqlite3, uuid, io, json
from datetime import date, timedelta
from pathlib import Path
import pandas as pd
import altair as alt
import qrcode
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A6
from reportlab.lib.utils import ImageReader
DB=Path(__file__).with_name('mobivax.db'); SCHEMA=Path(__file__).with_name('schema.sql')
def con():
 c=sqlite3.connect(DB);c.execute('PRAGMA foreign_keys=ON');return c
def q(sql,p=()):
 with con() as c:return pd.read_sql_query(sql,c,params=p)
with con() as c:c.executescript(SCHEMA.read_text())
def nid():return 'MVX-'+uuid.uuid4().hex[:10].upper()
def qr_payload(row):
 return json.dumps({'id':str(row['child_id']),'nom':str(row.get('last_name') or ''),'prenom':str(row.get('first_name') or '')},ensure_ascii=False,separators=(',',':'))
def make_qr(row):
 qr=qrcode.QRCode(version=None,error_correction=qrcode.constants.ERROR_CORRECT_M,box_size=8,border=2);qr.add_data(qr_payload(row));qr.make(fit=True);img=qr.make_image(fill_color='#0033A0',back_color='white');b=io.BytesIO();img.save(b,format='PNG');b.seek(0);return b
def make_card_pdf(row):
 out=io.BytesIO();w,h=A6;c=canvas.Canvas(out,pagesize=A6);c.setFillColorRGB(0,51/255,160/255);c.rect(0,h-66,w,66,fill=1,stroke=0);c.setFillColorRGB(1,1,1);c.setFont('Helvetica-Bold',16);c.drawString(18,h-29,'MOBIVAX');c.setFont('Helvetica',8);c.drawString(18,h-45,'CARTE ID DE VACCINATION');c.setFillColorRGB(0,51/255,160/255);c.setFont('Helvetica-Bold',10);c.drawString(18,h-91,'Nom');c.setFont('Helvetica',11);c.drawString(18,h-107,str(row.get('last_name') or '-')[:32]);c.setFont('Helvetica-Bold',10);c.drawString(18,h-127,'Prenom');c.setFont('Helvetica',11);c.drawString(18,h-143,str(row.get('first_name') or '-')[:32]);c.setFont('Helvetica-Bold',10);c.drawString(18,h-164,'ID Mobivax');c.setFont('Helvetica-Bold',12);c.drawString(18,h-181,str(row['child_id']));qr=make_qr(row);c.drawImage(ImageReader(qr),w-128,52,105,105,preserveAspectRatio=True,mask='auto');c.setFont('Helvetica',6.8);c.setFillColorRGB(.32,.38,.43);c.drawString(18,28,'QR: Nom + Prenom + ID Mobivax');c.drawRightString(w-18,28,'Prototype');c.showPage();c.save();out.seek(0);return out.getvalue()
def csvb(df):return df.to_csv(index=False).encode('utf-8-sig')
st.set_page_config('Mobivax Tracker','💉',layout='wide')
st.markdown('''<style>:root{--b:#0033A0;--t:#5CB8B2;--bg:#F5F8FA}.stApp{background:var(--bg)}.block-container{max-width:1500px}[data-testid="stSidebar"]{background:linear-gradient(180deg,#0033A0,#00256F)}[data-testid="stSidebar"] *{color:white!important}.hero{background:linear-gradient(110deg,#0033A0,#5CB8B2);color:white;padding:24px;border-radius:18px;margin-bottom:15px}.hero h2{color:white;margin:0}.card{background:white;border:1px solid #e4ebf0;border-radius:16px;padding:17px;box-shadow:0 4px 16px #0033A010}.kpi{font-size:1.6rem;font-weight:800;color:#0033A0}.flow{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.node{flex:1;min-width:120px;text-align:center;padding:13px;background:#eef8f7;border-radius:12px;color:#0033A0;font-weight:700}.arrow{color:#5CB8B2;font-size:1.4rem}.stButton>button,.stFormSubmitButton>button{background:linear-gradient(90deg,#0033A0,#5CB8B2)!important;color:white!important;border:0!important;border-radius:10px!important;font-weight:700!important}</style>''',unsafe_allow_html=True)
st.markdown('<div class="hero"><h2>💉 Mobivax Tracker</h2><div>Continuité vaccinale des enfants en mobilité</div></div>',unsafe_allow_html=True)
st.warning("PROTOTYPE — données fictives uniquement jusqu'à validation sécurité et protection des données.")
menu=['🏠 Tableau de bord','👶 Enregistrer','🧭 Mobilité','💉 Vaccination','📅 Planification','📋 Suivi','🔄 Transferts','📄 Dossier','🪪 Carte ID / QR','⚙️ Comptes','🌍 Pays'];page=st.sidebar.radio('Navigation',menu)
try:
 with con() as db:db.execute('SELECT 1');st.sidebar.success('● Connecté • Base disponible')
except Exception:st.sidebar.error('● Hors connexion')
children=q("SELECT child_id,COALESCE(first_name,'')||' '||COALESCE(last_name,'') nom FROM children ORDER BY registration_date DESC");cm={f"{r.child_id} • {r.nom.strip() or 'Sans nom'}":r.child_id for _,r in children.iterrows()}
def child():
 if not cm:st.info("Enregistrez d'abord un enfant.");return None
 return cm[st.selectbox('Enfant',list(cm))]
if page=='🏠 Tableau de bord':
 today=date.today().isoformat();vals=[('👶',int(q('SELECT COUNT(*) n FROM children').iloc[0,0]),'Enfants'),('💉',int(q('SELECT COUNT(*) n FROM vaccination_events').iloc[0,0]),'Doses'),('⚠️',int(q("SELECT COUNT(*) n FROM dose_schedule WHERE due_date<? AND status!='ADMINISTREE'",(today,)).iloc[0,0]),'En retard')];cols=st.columns(3)
 for c,(i,v,l) in zip(cols,vals):c.markdown(f'<div class="card">{i}<div class="kpi">{v}</div><div>{l}</div></div>',unsafe_allow_html=True)
 st.subheader('Carte des points de mobilité');m=q("SELECT latitude lat,longitude lon,child_id,stage_type,locality FROM mobility_events WHERE latitude IS NOT NULL AND longitude IS NOT NULL AND NOT(latitude=0 AND longitude=0)")
 if len(m):st.altair_chart(alt.Chart(m).mark_circle(size=130,color='#5CB8B2',stroke='#0033A0',strokeWidth=2).encode(longitude='lon:Q',latitude='lat:Q',tooltip=['child_id','stage_type','locality']).project(type='mercator').properties(height=420),use_container_width=True)
 else:st.info('Ajoutez latitude/longitude via Mobilité pour alimenter la carte.')
 e1,e2,e3=st.columns(3);e1.download_button('⬇️ Enfants CSV',csvb(q('SELECT * FROM children')),'enfants.csv','text/csv');e2.download_button('⬇️ Mobilité CSV',csvb(q('SELECT * FROM mobility_events')),'mobilite.csv','text/csv');e3.download_button('⬇️ Suivi CSV',csvb(q('SELECT * FROM follow_up_tasks')),'suivi.csv','text/csv')
elif page=='👶 Enregistrer':
 with st.form('f'):
  a,b,c=st.columns(3);fn=a.text_input('Prénom');ln=b.text_input('Nom');sx=c.selectbox('Sexe',['U','F','M','I']);bd=a.date_input('Naissance',value=None);site=b.text_input('Site');ok=st.form_submit_button('➕ Créer')
 if ok:
  x=nid()
  with con() as db:db.execute('INSERT INTO children(child_id,qr_code,first_name,last_name,sex,birth_date,registration_date,registration_site) VALUES(?,?,?,?,?,?,?,?)',(x,x,fn,ln,sx,bd.isoformat() if bd else None,date.today().isoformat(),site))
  st.success(f'ID créé : {x}')
elif page=='🧭 Mobilité':
 x=child()
 if x:
  with st.form('m'):
   typ=st.selectbox('Étape',['PROVENANCE','TRANSIT','DESTINATION_DECLAREE','DESTINATION_CONFIRMEE']);a,b,c=st.columns(3);loc=a.text_input('Localité');pt=b.text_input('PoE/point');status=c.selectbox('Statut',['EN_TRANSIT','ARRIVE','INCONNU']);lat=a.number_input('Latitude',value=0.0,format='%.6f');lon=b.number_input('Longitude',value=0.0,format='%.6f');ok=st.form_submit_button('Ajouter')
  if ok:
   with con() as db:db.execute('INSERT INTO mobility_events(child_id,stage_type,locality,service_point,arrival_date,latitude,longitude,movement_status) VALUES(?,?,?,?,?,?,?,?)',(x,typ,loc,pt,date.today().isoformat(),lat,lon,status))
elif page=='💉 Vaccination':
 x=child()
 if x:
  with st.form('v'):
   a,b,c=st.columns(3);code=a.text_input('Code');ant=b.text_input('Antigène');dose=c.text_input('Dose');d=a.date_input('Date',date.today());proof=b.selectbox('Preuve',['CARNET','REGISTRE','DECLARATION']);ok=st.form_submit_button('💉 Enregistrer')
  if ok:
   with con() as db:db.execute('INSERT INTO vaccination_events(child_id,vaccine_code,antigen_name,dose_number,administration_date,verification_source) VALUES(?,?,?,?,?,?)',(x,code,ant,dose,d.isoformat(),proof))
elif page=='📅 Planification':
 x=child();st.info('Planification disponible pour les dossiers enregistrés.')
elif page=='📋 Suivi':st.dataframe(q('SELECT * FROM follow_up_tasks'),use_container_width=True)
elif page=='🔄 Transferts':st.dataframe(q('SELECT * FROM referrals'),use_container_width=True)
elif page=='📄 Dossier':
 x=child()
 if x:st.dataframe(q('SELECT * FROM children WHERE child_id=?',(x,)),use_container_width=True)
elif page=='🪪 Carte ID / QR':
 st.header('Carte ID de vaccination avec QR code')
 st.caption('Le QR code encode : ID Mobivax + Nom + Prénom. Ne pas utiliser avec des données réelles avant validation de la gouvernance et des contrôles d’accès.')
 x=child()
 if x:
  d=q('SELECT child_id,first_name,last_name,registration_site FROM children WHERE child_id=?',(x,))
  if len(d):
   row=d.iloc[0].to_dict();left,right=st.columns([1,2])
   with left:st.image(make_qr(row).getvalue(),width=220)
   with right:
    st.markdown(f"### {row.get('last_name') or '-'} {row.get('first_name') or '-'}")
    st.markdown(f"**ID : {row['child_id']}**")
    st.code(qr_payload(row),language='json')
    st.download_button('🖨️ Télécharger la carte PDF A6',make_card_pdf(row),f"{row['child_id']}_carte_ID.pdf",'application/pdf',use_container_width=True)
    st.download_button('⬇️ Télécharger le QR PNG',make_qr(row).getvalue(),f"{row['child_id']}_QR.png",'image/png',use_container_width=True)
 ids=q('SELECT child_id,first_name,last_name,registration_date,registration_site FROM children ORDER BY registration_date DESC');st.download_button('⬇️ Exporter état des cartes ID',csvb(ids),'etat_cartes_ID.csv','text/csv');st.dataframe(ids,use_container_width=True,hide_index=True)
elif page=='⚙️ Comptes':st.info('Production : Entra ID/OIDC + MFA + RBAC serveur requis.')
elif page=='🌍 Pays':st.dataframe(q('SELECT * FROM countries'),use_container_width=True)
