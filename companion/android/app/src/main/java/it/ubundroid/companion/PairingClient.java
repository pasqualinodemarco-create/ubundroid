package it.ubundroid.companion;

import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.cert.CertificateException;
import java.security.cert.X509Certificate;
import javax.net.ssl.HttpsURLConnection;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManager;
import javax.net.ssl.X509TrustManager;
import org.json.JSONObject;

final class PairingClient {
    static void validateHost(String host) {
        if (host == null || !host.matches("[0-9]{1,3}(\\.[0-9]{1,3}){3}"))
            throw new IllegalArgumentException("Inserisci l’indirizzo IPv4 del PC");
        for (String component : host.split("\\."))
            if (Integer.parseInt(component) > 255) throw new IllegalArgumentException("Indirizzo non valido");
    }
    static JSONObject request(String host, int port, String fingerprint, String path,
            JSONObject payload, String bearer) throws Exception {
        validateHost(host);
        if (port < 1 || port > 65535 || fingerprint == null || !fingerprint.matches("[0-9a-f]{64}"))
            throw new IllegalArgumentException("Invito non valido");
        X509TrustManager trust = new X509TrustManager() {
            public X509Certificate[] getAcceptedIssuers() { return new X509Certificate[0]; }
            public void checkClientTrusted(X509Certificate[] chain, String auth) throws CertificateException {
                throw new CertificateException("Certificati client non supportati");
            }
            public void checkServerTrusted(X509Certificate[] chain, String auth) throws CertificateException {
                try {
                    if (chain == null || chain.length == 0) throw new CertificateException("Certificato assente");
                    chain[0].checkValidity();
                    byte[] actual = MessageDigest.getInstance("SHA-256").digest(chain[0].getEncoded());
                    byte[] expected = new byte[32];
                    for (int i = 0; i < 32; i++) expected[i] = (byte) Integer.parseInt(fingerprint.substring(i*2, i*2+2), 16);
                    if (!MessageDigest.isEqual(actual, expected)) throw new CertificateException("Identità del PC cambiata");
                } catch (CertificateException e) { throw e; }
                catch (Exception e) { throw new CertificateException(e); }
            }
        };
        SSLContext ssl = SSLContext.getInstance("TLS");
        ssl.init(null, new TrustManager[]{trust}, null);
        HttpsURLConnection connection = (HttpsURLConnection) new URL("https", host, port, path).openConnection();
        connection.setSSLSocketFactory(ssl.getSocketFactory());
        // The exact certificate fingerprint from the invitation is the peer identity, not its changing LAN IP.
        connection.setHostnameVerifier((hostname, session) -> hostname.equals(host));
        connection.setInstanceFollowRedirects(false);
        connection.setConnectTimeout(10000);
        connection.setReadTimeout(40000);
        try {
            if (bearer != null) connection.setRequestProperty("Authorization", "Bearer " + bearer);
            if (payload != null) {
                connection.setRequestMethod("POST");
                connection.setDoOutput(true);
                connection.setRequestProperty("Content-Type", "application/json");
                byte[] data = payload.toString().getBytes(StandardCharsets.UTF_8);
                connection.setFixedLengthStreamingMode(data.length);
                try (java.io.OutputStream stream = connection.getOutputStream()) { stream.write(data); }
            }
            int status = connection.getResponseCode();
            java.io.InputStream stream = status >= 400 ? connection.getErrorStream() : connection.getInputStream();
            if (stream == null) throw new java.io.IOException("Risposta del PC assente");
            java.io.ByteArrayOutputStream result = new java.io.ByteArrayOutputStream();
            try (java.io.InputStream input = stream) {
                byte[] buffer = new byte[1024]; int count;
                while ((count = input.read(buffer)) != -1) {
                    if (result.size() + count > 16384) throw new java.io.IOException("Risposta troppo grande");
                    result.write(buffer, 0, count);
                }
            }
            JSONObject response = new JSONObject(result.toString("UTF-8"));
            if (status != 200) throw new java.io.IOException(response.optString("error", "Connessione rifiutata: " + status));
            return response;
        } finally { connection.disconnect(); }
    }
}
