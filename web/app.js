(function () {
  "use strict";

  var form = document.getElementById("build-form");
  var mapSelect = document.getElementById("map");
  var mapWarningBox = document.getElementById("map-warning");
  var buildBtn = document.getElementById("build");
  var errorBox = document.getElementById("error");
  var warningBox = document.getElementById("result-warning");
  var result = document.getElementById("result");
  var downloadLink = document.getElementById("download");
  var copyBtn = document.getElementById("copy");
  var state = { code: "", filename: "", blobUrl: "", busy: false, copyTimer: 0 };

  function setText(id, value) {
    document.getElementById(id).textContent = value;
  }

  function setBusy(busy) {
    state.busy = busy;
    buildBtn.disabled = busy;
    buildBtn.classList.toggle("loading", busy);
    buildBtn.querySelector(".btn-label").textContent = busy ? "Building..." : "Build and save .txt";
  }

  function showError(message) {
    errorBox.textContent = message;
    errorBox.hidden = false;
  }

  function updateMapWarning() {
    if (!mapWarningBox || !mapSelect) return;
    var option = mapSelect.options[mapSelect.selectedIndex];
    var text = option ? (option.getAttribute("data-route-warning") || "") : "";
    mapWarningBox.textContent = text;
    mapWarningBox.hidden = !text;
  }

  if (mapSelect) {
    mapSelect.addEventListener("change", updateMapWarning);
    updateMapWarning();
  }

  function setDownload() {
    if (state.blobUrl) URL.revokeObjectURL(state.blobUrl);
    state.blobUrl = URL.createObjectURL(new Blob([state.code], { type: "text/plain;charset=utf-8" }));
    downloadLink.href = state.blobUrl;
    downloadLink.download = state.filename;
  }

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    if (state.busy) return;
    errorBox.hidden = true;
    warningBox.hidden = true;
    result.hidden = true;
    setBusy(true);

    var formData = new FormData(form);
    var selected = mapSelect.options[mapSelect.selectedIndex];
    var mapLabel = selected.getAttribute("data-map-label") || selected.textContent;
    var teamSize = Number(formData.get("team_size"));
    try {
      var response = await fetch("build.php", { method: "POST", body: formData });
      var code = await response.text();
      if (!response.ok) {
        throw new Error(code.trim() || "The script could not be built.");
      }
      var disposition = response.headers.get("Content-Disposition") || "";
      var nameMatch = disposition.match(/filename="([^"]+)"/);
      var filename = nameMatch ? nameMatch[1] : "human_ai.txt";
      var lines = (code.match(/\n/g) || []).length;
      var elementsRaw = response.headers.get("X-Human-AI-Elements") || "";
      var elements = Number(elementsRaw);
      var warning = (response.headers.get("X-Human-AI-Warning") || "").trim();
      var details = filename + " · " + code.length.toLocaleString() + " characters · " + lines.toLocaleString() + " lines";
      if (elementsRaw && !isNaN(elements)) {
        details += " · " + elements.toLocaleString() + " estimated elements";
      }
      state.code = code;
      state.filename = filename;
      setText("result-title", mapLabel + " · " + teamSize + "v" + teamSize);
      setText("result-file", details);
      if (warning) {
        warningBox.textContent = warning;
        warningBox.hidden = false;
      } else {
        warningBox.textContent = "";
        warningBox.hidden = true;
      }
      setDownload();
      result.hidden = false;
      downloadLink.click();
      result.scrollIntoView({ behavior: "smooth", block: "nearest" });
    } catch (err) {
      warningBox.hidden = true;
      showError(err && err.message ? err.message : "The script could not be built.");
    } finally {
      setBusy(false);
    }
  });

  form.addEventListener("change", function () {
    result.hidden = true;
    errorBox.hidden = true;
    warningBox.hidden = true;
    updateMapWarning();
  });

  copyBtn.addEventListener("click", async function () {
    if (!state.code) return;
    var copied = false;
    try {
      await navigator.clipboard.writeText(state.code);
      copied = true;
    } catch (err) {
      var area = document.createElement("textarea");
      area.value = state.code;
      area.setAttribute("readonly", "");
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      try { copied = document.execCommand("copy"); } catch (copyErr) { copied = false; }
      area.remove();
    }
    copyBtn.textContent = copied ? "Copied" : "Copy failed";
    window.clearTimeout(state.copyTimer);
    state.copyTimer = window.setTimeout(function () {
      copyBtn.textContent = "Copy code";
    }, 1800);
  });
})();
