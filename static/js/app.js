const ui = {
    url: document.getElementById("youtubeUrl"),
    btn: document.getElementById("btnStart"),
    progress: document.getElementById("progressArea"),
    progressPlaceholder: document.getElementById("progressPlaceholder"),
    status: document.getElementById("statusText"),
    logs: document.getElementById("logs"),
    resultSection: document.getElementById("resultSection"),
    clipsGrid: document.getElementById("clipsGrid"),
    clipCount: document.getElementById("clipCount"),
};

function log(msg) {
    const entry = document.createElement("div");
    entry.textContent = `> ${msg}`;
    ui.logs.appendChild(entry);
    ui.logs.scrollTop = ui.logs.scrollHeight;
}

async function startProcess() {
    const url = ui.url.value.trim();
    if (!url) {
        alert("Mohon lengkapi URL Video");
        return;
    }

    ui.btn.disabled = true;
    ui.btn.classList.add("opacity-50", "cursor-not-allowed");
    ui.progress.classList.remove("hidden");
    ui.progressPlaceholder?.classList.add("hidden");

    try {
        ui.status.textContent = "Tahap 1: AI Menganalisis Transkrip (Mencari 10 Klip)...";
        log("Mengambil transkrip dan mengirim ke Gemini AI...");

        const analyzeRes = await fetch("/api/analyze", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ url }),
        });

        const analyzeData = await analyzeRes.json();
        if (analyzeData.status !== "success") {
            throw new Error(analyzeData.message);
        }

        log(`AI menemukan ${analyzeData.clips.length} momen potensial.`);
        log("Data klip diterima. Memulai proses download & cutting...");

        ui.status.textContent = "Tahap 2: Download Video & Smart Crop (FFmpeg)...";
        log("Mendownload source video (bisa memakan waktu)...");

        const processRes = await fetch("/api/process_batch", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ url, clips: analyzeData.clips }),
        });

        const processData = await processRes.json();
        if (processData.status !== "success") {
            throw new Error(processData.message);
        }

        log("Semua klip berhasil dipotong!");
        renderResults(processData.results);
    } catch (e) {
        log(`ERROR: ${e.message}`);
        alert(`Terjadi kesalahan: ${e.message}`);
    } finally {
        ui.progress.classList.add("hidden");
        ui.progressPlaceholder?.classList.remove("hidden");
        ui.btn.disabled = false;
        ui.btn.classList.remove("opacity-50", "cursor-not-allowed");
    }
}

function renderResults(files) {
    ui.resultSection.classList.remove("hidden");
    ui.clipCount.innerText = files.length;
    ui.clipsGrid.innerHTML = "";

    files.forEach((file) => {
        const card = document.createElement("div");
        card.className = "glass rounded-2xl overflow-hidden flex flex-col border border-white/5";
        card.innerHTML = `
            <div class="aspect-[9/16] bg-black relative group">
                <video controls class="w-full h-full object-cover">
                    <source src="${file.url}" type="video/mp4">
                </video>
            </div>
            <div class="p-4 flex-grow flex flex-col justify-between gap-3">
                <h4 class="font-bold text-sm leading-5 line-clamp-2">${file.title}</h4>
                <a href="${file.url}" download class="w-full bg-white/10 hover:bg-white/20 text-white py-2 rounded-lg text-xs font-bold text-center transition">
                    Download Video
                </a>
            </div>
        `;
        ui.clipsGrid.appendChild(card);
    });
}

document.addEventListener("DOMContentLoaded", () => {
    ui.btn.addEventListener("click", startProcess);
});
