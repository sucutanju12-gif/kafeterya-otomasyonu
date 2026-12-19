#  Kafeterya Otomasyonu (POS, Sepet ve Stok Takibi)

Python, ilişkisel SQLite veritabanı (`FOREIGN KEY`, `INNER JOIN`, atomik transaction), Pandas, Plotly ve Streamlit kullanılarak geliştirilmiş; anlık adisyon/sepet yönetimi, otomatik stok düşümü, kritik stok uyarıları ve Z-raporu analizi sunan web tabanlı kasa (POS) uygulaması.

🔗 **Canlı Demo:** [Uygulamayı Tarayıcıda Aç](https://kafeterya-otomasyonu.streamlit.app)

---

##  Öne Çıkan Özellikler

* **Anlık Adisyon ve Sepet Yönetimi (POS):** `st.session_state` ile masa/paket servis bazlı çoklu ürün sepeti oluşturma, stok sınırına göre adet doğrulama ve ödeme tipi seçimi.
* **Atomik Sipariş ve Otomatik Stok Düşümü:** Sipariş onaylandığında tüm kalemler için ön stok kontrolü yapılır; tek bir veritabanı işlemi (`commit/rollback`) içinde sipariş başlığı, satır detayları kaydedilir ve ürün stokları otomatik düşürülür.
* **Tarihsel Fiyat/Maliyet Koruması:** `siparis_detay` tablosunda satış anındaki birim fiyat ve maliyet saklanır; ileride menüye zam yapıldığında geçmiş ciro ve net kâr raporları bozulmaz.
* **Menü, Stok ve Kritik Eşik Takibi:** Ürün ekleme, fiyat/maliyet/stok güncelleme, kritik stok seviyesinin altındaki ürünler için ana ekranda uyarı paneli ve satış geçmişi olan ürünlerin silinmesine karşı `FOREIGN KEY` koruması.
* **Z-Raporu ve İnteraktif Analitik Panel:** Ödeme tipi ve masaya göre filtrelenebilir satış geçmişi, Excel uyumlu (`utf-8-sig`) CSV dışa aktarma, Plotly ile en çok ciro getiren ürünler, kategori bazlı ciro/kâr karşılaştırması ve ödeme tipi dağılımı grafikleri.
* **Tek Tıkla Demo Modu:** Örnek kafe menüsü, kritik stok senaryoları ve geçmiş satış kayıtlarını tek butonla yükleme ve onaylı sıfırlama.

## 🤖 Geliştirme Süreci ve Yapay Zekâ Kullanımı

Bu proje, **yapay zekâ destekli geliştirme (AI-assisted development)** yaklaşımıyla oluşturulmuştur. Geliştirme sürecinde yapay zekâ araçlarından kod taslakları, hata ayıklama (debugging) ve mimari değerlendirme konularında destek alınmış; veritabanı şemasının kurgulanması, iş kurallarının yerel ortamda test edilmesi, arayüz iyileştirmeleri, Git/GitHub sürüm yönetimi ve Streamlit Community Cloud üzerinde canlıya alma süreçleri tarafımdan yürütülmüştür.

---

##  Proje Mimarisi

| Dosya | Sorumluluk |
|---|---|
| `app.py` | Sekmeli POS arayüzü, `st.session_state` sepet yönetimi, KPI kartları ve filtreleme |
| `database.py` | 3 tablolu SQLite şeması (`urunler`, `siparisler`, `siparis_detay`), atomik satış ve `INNER JOIN` sorguları |
| `grafikler.py` | Plotly Express ile ürün ciro, kategori ciro/kâr ve ödeme dağılımı grafikleri |
| `.streamlit/config.toml` | Özel uygulama teması |

---

##  Yerel Ortamda Çalıştırma

```bash
git clone [https://github.com/sucutanju12-gif/kafeterya-otomasyonu.git](https://github.com/sucutanju12-gif/kafeterya-otomasyonu.git)
cd kafeterya-otomasyonu
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py



