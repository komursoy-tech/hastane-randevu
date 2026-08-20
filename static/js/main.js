document.addEventListener("DOMContentLoaded", () => {
    // 1. Poliklinik değiştiğinde doktorları getiren dinamik Fetch isteği
    const poliklinikSelect = document.getElementById("poliklinikSelect");
    const doktorSelect = document.getElementById("doktorSelect");

    if (poliklinikSelect && doktorSelect) {
        poliklinikSelect.addEventListener("change", async (e) => {
            const poliklinikId = e.target.value;
            
            if (!poliklinikId) {
                doktorSelect.innerHTML = '<option value="">Önce poliklinik seçiniz</option>';
                doktorSelect.disabled = true;
                return;
            }

            doktorSelect.disabled = true;
            doktorSelect.innerHTML = '<option value="">Doktorlar yükleniyor...</option>';

            try {
                const response = await fetch(`/api/doktorlar/${poliklinikId}`);
                const doktorlar = await response.json();

                doktorSelect.innerHTML = '<option value="">Doktor Seçiniz</option>';
                doktorlar.forEach(doc => {
                    const option = document.createElement("option");
                    option.value = doc.id;
                    option.textContent = doc.isim;
                    doktorSelect.appendChild(option);
                });
                doktorSelect.disabled = false;
            } catch (err) {
                console.error("Doktor verileri alınamadı:", err);
                doktorSelect.innerHTML = '<option value="">Hata oluştu!</option>';
            }
        });
    }

    // 2. Muayene ekranında dinamik NoSQL parametre satırı ekleme
    const btnParametreEkle = document.getElementById("btnParametreEkle");
    if (btnParametreEkle) {
        btnParametreEkle.addEventListener("click", () => {
            const kutu = document.getElementById("parametreKutusu");
            const yeniSatir = document.createElement("div");
            yeniSatir.className = "row g-2 mb-2 parametre-satir";
            yeniSatir.innerHTML = `
                <div class="col-6">
                    <input type="text" name="parametre_adi[]" class="form-control form-control-sm" placeholder="Parametre Adı" required>
                </div>
                <div class="col-6">
                    <input type="text" name="parametre_degeri[]" class="form-control form-control-sm" placeholder="Değer" required>
                </div>
            `;
            kutu.appendChild(yeniSatir);
        });
    }
});