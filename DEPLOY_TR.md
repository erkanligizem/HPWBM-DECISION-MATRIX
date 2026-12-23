# Herkese açık link (Streamlit Community Cloud, ücretsiz)

Bu klasör yayına hazır. Yayını senin hesabınla açman gerekiyor, ben senin yerine açamam.

1. github.com'da hesap aç (varsa gir). Sağ üstte **+ > New repository**: adı `mud-selector`, **Public**, **Create repository**.
2. Açılan sayfada **uploading an existing file** linkine tıkla. Bu klasörün içindeki her şeyi sürükle (`app.py`, `engine.py`, `data` klasörü, `.streamlit` klasörü dahil). **Commit changes** de.
   - Not: `.streamlit` klasörü gizli olabilir. Mac'te Finder'da Cmd+Shift+. ile gizli dosyaları göster.
3. share.streamlit.io adresine git, **Continue with GitHub** ile gir.
4. **Create app** > **Deploy a public app from GitHub**. Repo: `mud-selector`, Branch: `main`, Main file path: `app.py`. İstersen **App URL** kısmına kısa bir ad yaz. **Deploy**.
5. 2-3 dakika sonra `https://<adın>.streamlit.app` gibi bir link çıkar. Bu link herkese açıktır, WhatsApp'tan veya sunumda paylaşabilirsin.

Dikkat:
- Ücretsiz uygulamalar bir süre kullanılmazsa uyur. Linke girince "Wake up" düğmesi çıkar, bir dakikada açılır. Jüriden önce bir kere açıp ısıt.
- Depo herkese açık olduğu için içindeki Excel dosyası da herkes tarafından indirilebilir. Bu pakette hizmet şirketi kılavuzundan gelen satırlar çıkarılmıştır (`make_public.py`).
- Bilgi tabanını güncellemek için GitHub'da `data/knowledge_base.xlsx` dosyasını yenisiyle değiştir, uygulama kendini günceller.
