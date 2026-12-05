package tech.olimpo.coco;
import android.content.*;import android.net.Uri;import java.io.*;import java.util.zip.*;
/** Episodi, vestiti e nuovi personaggi in pacchetti .zip: importa → valida → anteprima → attiva → torna indietro.
 *  Un pacchetto contiene solo dati (pet.json, immagini, audio, testi): mai codice.
 *  Precedenza: un pacchetto importato e attivato vince sul Natale automatico di dicembre (l'ha scelto Marta). */
final class Episodios {
 static final int MAX_ARCHIVOS=64;static final long MAX_ARCHIVO=16L<<20,MAX_TOTAL=30L<<20;
 static final String[] PERMITIDOS={".json",".png",".webp",".mp3",".ogg",".md",".txt"};

 /** Estrae lo zip in una cartella di prova controllando ogni voce. Restituisce la cartella che contiene pet.json. */
 static File desempaqueta(Context c,Uri uri)throws PetPack.Invalido{
  File tmp=new File(c.getCacheDir(),"episodio-"+System.currentTimeMillis());
  if(!tmp.mkdirs())throw new PetPack.Invalido("No hay espacio para preparar el paquete.");
  int n=0;long total=0;
  try(InputStream in=c.getContentResolver().openInputStream(uri)){
   if(in==null)throw new PetPack.Invalido("No se puede abrir el archivo.");
   ZipInputStream z=new ZipInputStream(new BufferedInputStream(in));
   String base=tmp.getCanonicalPath()+File.separator;ZipEntry e;
   while((e=z.getNextEntry())!=null){
    if(++n>MAX_ARCHIVOS)throw new PetPack.Invalido("El paquete tiene demasiados archivos.");
    String name=e.getName();
    if(name.contains("..")||name.startsWith("/")||name.contains("\\")||name.contains(":"))throw new PetPack.Invalido("El paquete contiene una ruta no permitida ("+name+").");
    if(e.isDirectory())continue;
    String low=name.toLowerCase(java.util.Locale.ROOT);boolean ok=false;for(String x:PERMITIDOS)if(low.endsWith(x))ok=true;
    if(!ok)throw new PetPack.Invalido("El paquete contiene un tipo de archivo no permitido ("+name+").");
    File out=new File(tmp,name);if(!out.getCanonicalPath().startsWith(base))throw new PetPack.Invalido("El paquete contiene una ruta no permitida ("+name+").");
    File dir=out.getParentFile();if(dir!=null)dir.mkdirs();long size=0;
    try(OutputStream o=new FileOutputStream(out)){byte[] b=new byte[8192];int r;while((r=z.read(b))>0){size+=r;total+=r;if(size>MAX_ARCHIVO||total>MAX_TOTAL)throw new PetPack.Invalido("El paquete es demasiado grande.");o.write(b,0,r);}}
   }
  }catch(PetPack.Invalido p){borra(tmp);throw p;}
  catch(ZipException ex){borra(tmp); // da Android 14 è il sistema stesso a bloccare i percorsi «..» negli zip
   String m=String.valueOf(ex.getMessage());throw new PetPack.Invalido(m.contains("path")?"El paquete contiene una ruta no permitida.":"El archivo está dañado o no es un paquete de Coco.");}
  catch(Exception ex){borra(tmp);throw new PetPack.Invalido("El archivo está dañado o no es un paquete de Coco.");}
  if(n==0){borra(tmp);throw new PetPack.Invalido("El archivo está vacío o no es un .zip.");}
  // pacchetti zippati con una cartella in cima: si entra nella cartella
  if(!new File(tmp,"pet.json").exists()){File[] hijos=tmp.listFiles();if(hijos!=null&&hijos.length==1&&hijos[0].isDirectory()&&new File(hijos[0],"pet.json").exists())return hijos[0];}
  return tmp;
 }
 /** Attiva un pacchetto validato: lo copia tra gli episodi di Coco e ricorda il precedente per tornare indietro. */
 static void activa(Context c,File origen,PetPack p)throws IOException{
  File packs=new File(c.getFilesDir(),"episodios");packs.mkdirs();
  File destino=new File(packs,p.id.replaceAll("[^a-zA-Z0-9_-]","_")+"-v"+p.version);
  if(destino.exists())borra(destino);
  copia(origen,destino);
  CocoState s=new CocoState(c);String actual=s.get("episodio_activo","");
  if(!actual.equals(destino.getAbsolutePath()))s.put("episodio_anterior",actual); // "" = il Coco di sempre
  s.put("episodio_activo",destino.getAbsolutePath());
 }
 /** Torna al pacchetto precedente (o al Coco di sempre); ripetuto, rimette quello di prima. */
 static void vuelveAtras(Context c){CocoState s=new CocoState(c);String ant=s.get("episodio_anterior",""),act=s.get("episodio_activo","");s.put("episodio_activo",ant);s.put("episodio_anterior",act);}
 static void cocoDeSiempre(Context c){CocoState s=new CocoState(c);String act=s.get("episodio_activo","");if(!act.isEmpty())s.put("episodio_anterior",act);s.put("episodio_activo","");}
 /** Il pacchetto importato attivo, o null: allora si usa quello dell'app (col Natale automatico a dicembre). */
 static PetPack activo(Context c){String d=new CocoState(c).get("episodio_activo","");if(d.isEmpty())return null;File f=new File(d);return f.isDirectory()?PetPack.loadDir(f):null;}
 static void copia(File a,File b)throws IOException{if(a.isDirectory()){b.mkdirs();File[] l=a.listFiles();if(l!=null)for(File x:l)copia(x,new File(b,x.getName()));}else{try(InputStream i=new FileInputStream(a);OutputStream o=new FileOutputStream(b)){byte[] buf=new byte[8192];int r;while((r=i.read(buf))>0)o.write(buf,0,r);}}}
 static void borra(File f){if(f==null)return;File[] l=f.listFiles();if(l!=null)for(File x:l)borra(x);f.delete();}
}
