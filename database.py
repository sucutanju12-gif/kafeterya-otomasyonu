from datetime import datetime, timedelta
import sqlite3

DB_NAME = "kafeterya.db"


def get_connection():
    """SQLite bağlantısı açar ve yabancı anahtar (FOREIGN KEY) denetimini etkinleştirir."""
    conn = sqlite3.connect(DB_NAME)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    """Ürünler, siparişler ve sipariş detay tablolarını oluşturur."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS urunler (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ad TEXT UNIQUE NOT NULL,
            kategori TEXT NOT NULL,
            fiyat REAL NOT NULL CHECK(fiyat > 0),
            maliyet REAL NOT NULL CHECK(maliyet >= 0),
            stok INTEGER NOT NULL CHECK(stok >= 0),
            kritik_stok INTEGER NOT NULL DEFAULT 5 CHECK(kritik_stok >= 0)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS siparisler (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            masa_no TEXT NOT NULL,
            odeme_tipi TEXT NOT NULL,
            toplam_tutar REAL NOT NULL,
            toplam_kar REAL NOT NULL,
            tarih_saat TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS siparis_detay (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            siparis_id INTEGER NOT NULL,
            urun_id INTEGER NOT NULL,
            adet INTEGER NOT NULL CHECK(adet >= 1),
            birim_fiyat REAL NOT NULL,
            birim_maliyet REAL NOT NULL,
            satir_toplam REAL NOT NULL,
            FOREIGN KEY (siparis_id) REFERENCES siparisler(id) ON DELETE CASCADE,
            FOREIGN KEY (urun_id) REFERENCES urunler(id)
        )
    """)

    conn.commit()
    conn.close()


# --- ÜRÜN VE STOK YÖNETİMİ ---
def urun_ekle(ad, kategori, fiyat, maliyet, stok, kritik_stok=5):
    """Menüye yeni ürün ekler."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO urunler (ad, kategori, fiyat, maliyet, stok, kritik_stok)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (ad.strip(), kategori, fiyat, maliyet, stok, kritik_stok),
        )
        conn.commit()
        return True, f"'{ad}' menüye eklendi."
    except sqlite3.IntegrityError:
        return False, "Bu isimde bir ürün menüde zaten bulunuyor."
    finally:
        conn.close()


def urunleri_getir():
    """Tüm ürünleri kategori ve ada göre sıralı döndürür."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, ad, kategori, fiyat, maliyet, stok, kritik_stok
        FROM urunler
        ORDER BY kategori ASC, ad ASC
    """)
    veriler = cursor.fetchall()
    conn.close()
    return veriler


def urun_guncelle(urun_id, fiyat, maliyet, stok, kritik_stok):
    """Ürünün fiyat, maliyet ve stok bilgilerini günceller."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        UPDATE urunler
        SET fiyat = ?, maliyet = ?, stok = ?, kritik_stok = ?
        WHERE id = ?
        """,
        (fiyat, maliyet, stok, kritik_stok, urun_id),
    )
    conn.commit()
    conn.close()
    return True, "Ürün ve stok bilgileri güncellendi."


def urun_sil(urun_id):
    """Satış geçmişi olmayan ürünü menüden siler."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM urunler WHERE id = ?", (urun_id,))
        conn.commit()
        return True, "Ürün menüden silindi."
    except sqlite3.IntegrityError:
        return False, "Bu ürünün geçmiş satış kayıtları bulunduğu için silinemez."
    finally:
        conn.close()


# --- SİPARİŞ (POS) VE ATOMİK STOK DÜŞÜMÜ ---
def siparis_olustur(masa_no, odeme_tipi, sepet):
    """
    Sepetteki tüm ürünler için stok kontrolü yapar; yeterliyse tek bir atomik
    işlemde (transaction) siparişi kaydeder ve stokları düşer.
    sepet formatı: [{"urun_id": int, "adet": int}, ...]
    """
    if not sepet:
        return False, "Sepet boş, sipariş oluşturulamadı."

    conn = get_connection()
    cursor = conn.cursor()
    try:
        kalemler = []
        toplam_tutar = 0.0
        toplam_kar = 0.0

        # 1. Tüm ürünler için güncel fiyat ve stok kontrolü
        for kalem in sepet:
            urun_id = int(kalem["urun_id"])
            adet = int(kalem["adet"])

            cursor.execute(
                "SELECT ad, fiyat, maliyet, stok FROM urunler WHERE id = ?",
                (urun_id,),
            )
            urun = cursor.fetchone()
            if not urun:
                conn.rollback()
                return False, f"ID #{urun_id} ürünü bulunamadı."

            ad, fiyat, maliyet, mevcut_stok = urun
            if mevcut_stok < adet:
                conn.rollback()
                return False, f"Yetersiz stok: '{ad}' için mevcut stok {mevcut_stok}, istenen {adet}."

            satir_toplam = fiyat * adet
            satir_kar = (fiyat - maliyet) * adet
            toplam_tutar += satir_toplam
            toplam_kar += satir_kar
            kalemler.append((urun_id, adet, fiyat, maliyet, satir_toplam))

        # 2. Sipariş başlığını kaydet
        simdi = datetime.now().strftime("%Y-%m-%d %H:%M")
        cursor.execute(
            """
            INSERT INTO siparisler (masa_no, odeme_tipi, toplam_tutar, toplam_kar, tarih_saat)
            VALUES (?, ?, ?, ?, ?)
            """,
            (masa_no, odeme_tipi, toplam_tutar, toplam_kar, simdi),
        )
        siparis_id = cursor.lastrowid

        # 3. Sipariş detaylarını ekle ve stoktan düş
        for urun_id, adet, fiyat, maliyet, satir_toplam in kalemler:
            cursor.execute(
                """
                INSERT INTO siparis_detay (siparis_id, urun_id, adet, birim_fiyat, birim_maliyet, satir_toplam)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (siparis_id, urun_id, adet, fiyat, maliyet, satir_toplam),
            )
            cursor.execute(
                "UPDATE urunler SET stok = stok - ? WHERE id = ?",
                (adet, urun_id),
            )

        conn.commit()
        return True, f"Sipariş #{siparis_id} ({masa_no}) onaylandı — Toplam: {toplam_tutar:,.2f} TL"
    except Exception as e:
        conn.rollback()
        return False, f"Sipariş kaydedilirken hata oluştu: {e}"
    finally:
        conn.close()


def siparisleri_getir():
    """Tüm sipariş başlıklarını en yeniden en eskiye döndürür."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, masa_no, odeme_tipi, toplam_tutar, toplam_kar, tarih_saat
        FROM siparisler
        ORDER BY tarih_saat DESC, id DESC
    """)
    veriler = cursor.fetchall()
    conn.close()
    return veriler


def siparis_detaylarini_getir():
    """Sipariş detaylarını ürün ve sipariş bilgileriyle JOIN ederek raporlama için döndürür."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT
            s.id AS siparis_id,
            s.tarih_saat,
            s.masa_no,
            s.odeme_tipi,
            u.ad AS urun_adi,
            u.kategori,
            d.adet,
            d.birim_fiyat,
            d.satir_toplam,
            (d.birim_fiyat - d.birim_maliyet) * d.adet AS satir_kar
        FROM siparis_detay d
        INNER JOIN siparisler s ON d.siparis_id = s.id
        INNER JOIN urunler u ON d.urun_id = u.id
        ORDER BY s.tarih_saat DESC, s.id DESC
    """)
    veriler = cursor.fetchall()
    conn.close()
    return veriler


# --- DEMO VERİSİ VE SIFIRLAMA ---
def ornek_veri_yukle():
    """Gerçekçi kafe menüsü, kritik stok örnekleri ve geçmiş siparişler yükler."""
    if urunleri_getir() or siparisleri_getir():
        return False, "Örnek veri yüklemek için önce mevcut verileri sıfırlamalısın."

    ornek_urunler = [
        ("Espresso", "Sıcak İçecek", 75.0, 22.0, 40, 10),
        ("Caffe Latte", "Sıcak İçecek", 110.0, 35.0, 32, 10),
        ("Türk Kahvesi", "Sıcak İçecek", 80.0, 20.0, 25, 8),
        ("Iced Americano", "Soğuk İçecek", 105.0, 28.0, 28, 8),
        ("Ev Yapımı Limonata", "Soğuk İçecek", 95.0, 25.0, 4, 8),       # Kritik stok
        ("San Sebastian Cheesecake", "Tatlı", 175.0, 65.0, 3, 5),      # Kritik stok
        ("Çikolatalı Brownie", "Tatlı", 130.0, 45.0, 12, 5),
        ("Kaşarlı Tost", "Atıştırmalık", 120.0, 42.0, 18, 6),
        ("Kruvasan", "Atıştırmalık", 90.0, 30.0, 15, 5),
        ("Su (0.5L)", "Soğuk İçecek", 25.0, 7.0, 60, 15),
    ]

    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.executemany(
            """
            INSERT INTO urunler (ad, kategori, fiyat, maliyet, stok, kritik_stok)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            ornek_urunler,
        )

        # Ürün fiyat/maliyet haritası (id: 1..10)
        fiyat_map = {idx + 1: (u[2], u[3]) for idx, u in enumerate(ornek_urunler)}
        simdi = datetime.now()

        ornek_siparisler = [
            # (masa, odeme, saat_once, [(urun_id, adet), ...])
            ("Masa 1", "Kredi Kartı", 50, [(2, 2), (6, 1)]),
            ("Masa 3", "Nakit", 48, [(3, 2), (8, 1), (10, 2)]),
            ("Masa 2", "Kredi Kartı", 27, [(4, 2), (7, 2)]),
            ("Paket Servis", "Online / QR", 25, [(1, 1), (9, 2)]),
            ("Masa 4", "Kredi Kartı", 6, [(2, 3), (6, 2), (5, 1)]),
            ("Masa 1", "Nakit", 4, [(8, 2), (4, 2), (10, 1)]),
            ("Masa 5", "Kredi Kartı", 2, [(3, 1), (7, 1), (2, 1)]),
            ("Paket Servis", "Online / QR", 1, [(4, 1), (9, 1), (1, 1)]),
        ]

        for masa, odeme, saat_once, kalemler in ornek_siparisler:
            zaman = (simdi - timedelta(hours=saat_once)).strftime("%Y-%m-%d %H:%M")
            toplam_tutar = sum(fiyat_map[uid][0] * adet for uid, adet in kalemler)
            toplam_kar = sum((fiyat_map[uid][0] - fiyat_map[uid][1]) * adet for uid, adet in kalemler)

            cursor.execute(
                """
                INSERT INTO siparisler (masa_no, odeme_tipi, toplam_tutar, toplam_kar, tarih_saat)
                VALUES (?, ?, ?, ?, ?)
                """,
                (masa, odeme, toplam_tutar, toplam_kar, zaman),
            )
            siparis_id = cursor.lastrowid

            for uid, adet in kalemler:
                fiyat, maliyet = fiyat_map[uid]
                cursor.execute(
                    """
                    INSERT INTO siparis_detay (siparis_id, urun_id, adet, birim_fiyat, birim_maliyet, satir_toplam)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (siparis_id, uid, adet, fiyat, maliyet, fiyat * adet),
                )

        conn.commit()
        return True, "Örnek kafe menüsü, kritik stok uyarıları ve satış geçmişi yüklendi."
    finally:
        conn.close()


def tum_verileri_temizle():
    """Foreign key sırasına uygun olarak tüm tabloları ve ID sayaçlarını sıfırlar."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM siparis_detay")
    cursor.execute("DELETE FROM siparisler")
    cursor.execute("DELETE FROM urunler")
    cursor.execute(
        "DELETE FROM sqlite_sequence WHERE name IN ('siparis_detay', 'siparisler', 'urunler')"
    )
    conn.commit()
    conn.close()