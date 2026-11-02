package it.ubundroid.companion;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.os.Build;
import android.widget.*;
import org.json.JSONObject;

public final class MainActivity extends Activity {
    private EditText invitation, address;
    private TextView status;
    private Button pair, check, forget;
    private SecureStore store;
    private JSONObject saved;
    private boolean busy;
    private TextView text(LinearLayout parent, String value, int size) {
        TextView view = new TextView(this); view.setText(value); view.setTextSize(size);
        view.setPadding(0, 10, 0, 10); parent.addView(view); return view;
    }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        store = new SecureStore(this);
        ScrollView scroll = new ScrollView(this);
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        int padding = (int) (24 * getResources().getDisplayMetrics().density);
        layout.setPadding(padding, padding, padding, padding);
        scroll.addView(layout); setContentView(scroll);
        LinearLayout brand = new LinearLayout(this); layout.addView(brand);
        TextView name = text(brand, "UBUNDROID", 28); name.setTextColor(Color.rgb(80, 24, 65));
        text(brand, "  0.2.0-dev1", 12);
        text(layout, "Associazione con Ubuntu", 22);
        text(layout, "Prototipo: telefono e PC sulla stessa rete locale. Non occorre attivare Debug Wi-Fi. Non sono ancora disponibili file o controllo schermo tramite questa app.", 16);
        invitation = new EditText(this); invitation.setHint("Incolla l’invito creato sul PC");
        invitation.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        layout.addView(invitation);
        pair = new Button(this); pair.setText("Associa al PC"); layout.addView(pair);
        text(layout, "PC già associato", 18);
        address = new EditText(this); address.setHint("Indirizzo IP del PC");
        address.setInputType(android.text.InputType.TYPE_CLASS_PHONE); layout.addView(address);
        check = new Button(this); check.setText("Verifica connessione"); layout.addView(check);
        forget = new Button(this); forget.setText("Dimentica questo PC"); layout.addView(forget);
        status = text(layout, "Crea un invito sul PC per iniziare.", 16);
        try { saved = store.load(); if (saved != null) { address.setText(saved.getString("host")); status.setText("Associazione salvata. Avvia il servizio sul PC e verifica la connessione."); } }
        catch (Exception e) { status.setText("Associazione salvata non leggibile. Premi Dimentica e associa di nuovo."); }
        pair.setOnClickListener(v -> preparePair());
        check.setOnClickListener(v -> reconnect());
        forget.setOnClickListener(v -> new AlertDialog.Builder(this).setTitle("Dimentica PC")
            .setMessage("Per revocare anche l’accesso sul PC usa Revoca telefoni nella finestra Ubuntu.")
            .setPositiveButton("Dimentica", (d,w) -> { store.clear(); saved=null; address.setText(""); status.setText("PC dimenticato."); updateButtons(); })
            .setNegativeButton("Annulla", null).show());
        acceptIntent(getIntent()); updateButtons();
    }
    @Override protected void onNewIntent(Intent intent) { super.onNewIntent(intent); acceptIntent(intent); }
    private void acceptIntent(Intent intent) {
        Uri data = intent.getData();
        if (data != null && "ubundroid".equals(data.getScheme()) && "pair".equals(data.getHost())) {
            invitation.setText(data.toString()); status.setText("Invito ricevuto. Verifica che provenga dal tuo PC e premi Associa.");
        }
    }
    private void updateButtons() {
        pair.setEnabled(!busy); check.setEnabled(!busy && saved!=null); forget.setEnabled(!busy);
        invitation.setEnabled(!busy); address.setEnabled(!busy);
    }
    private interface Work { String run() throws Exception; }
    private void work(Work operation) {
        if (busy) return; busy=true; updateButtons(); status.setText("Operazione in corso…");
        new Thread(() -> {
            String result;
            try { result=operation.run(); }
            catch (Exception e) { result="Operazione non riuscita: " + (e.getMessage()==null ? e.getClass().getSimpleName() : e.getMessage()); }
            final String message=result;
            runOnUiThread(() -> { busy=false; if (!isDestroyed()) { status.setText(message); updateButtons(); } });
        }, "ubundroid-pairing").start();
    }
    private void preparePair() {
        try {
            Uri uri=Uri.parse(invitation.getText().toString().trim());
            if (!"ubundroid".equals(uri.getScheme()) || !"pair".equals(uri.getHost())) throw new IllegalArgumentException("Invito non valido");
            String host=uri.getQueryParameter("host"), fp=uri.getQueryParameter("fp"), token=uri.getQueryParameter("invite");
            int port=Integer.parseInt(uri.getQueryParameter("port")); PairingClient.validateHost(host);
            if (fp==null || !fp.matches("[0-9a-f]{64}") || token==null || !token.matches("[A-Za-z0-9_-]{43}") || port<1 || port>65535)
                throw new IllegalArgumentException("Invito incompleto");
            new AlertDialog.Builder(this).setTitle("Associa al tuo PC")
                .setMessage("PC: " + host + "\nIdentità: " + fp.substring(0,16) + "\nConferma solo se l’invito proviene dal tuo computer. Dovrai confermare anche sul PC.")
                .setNegativeButton("Annulla",null).setPositiveButton("Associa",(d,w) -> work(() -> {
                    JSONObject body=new JSONObject().put("invite", token).put("name", Build.MANUFACTURER + " " + Build.MODEL);
                    JSONObject response=PairingClient.request(host,port,fp,"/v1/pair",body,null);
                    JSONObject data=new JSONObject().put("host",host).put("port",port).put("fp",fp)
                        .put("token",response.getString("token")).put("device_id",response.getString("device_id"));
                    store.save(data); saved=data;
                    runOnUiThread(() -> { if (!isDestroyed()) { address.setText(host); invitation.setText(""); } });
                    return "PC associato. L’associazione è stata salvata: puoi verificarla senza un nuovo invito.";
                })).show();
        } catch (Exception e) { status.setText("Invito non valido: copia tutto il link dal PC."); }
    }
    private void reconnect() {
        final String host=address.getText().toString().trim();
        work(() -> {
            JSONObject data=new JSONObject(saved.toString());
            JSONObject response=PairingClient.request(host,data.getInt("port"),data.getString("fp"),"/v1/status",null,data.getString("token"));
            if (!response.getBoolean("connected")) throw new java.io.IOException("PC non associato");
            data.put("host",host); store.save(data); saved=data;
            return "Connessione verificata con UBUNDROID " + response.getString("version") + ".";
        });
    }
}
