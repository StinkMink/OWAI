<?php
declare(strict_types=1);

require __DIR__ . '/maps.php';

$maps = map_catalog();
if (!$maps) {
    http_response_code(500);
    header('Content-Type: text/plain; charset=utf-8');
    exit('No map scripts found. Run gen.py and upload dist/ and navmeshes/ next to the web folder.');
}
$defaultMap = isset($maps[DEFAULT_MAP]) ? DEFAULT_MAP : (string) array_key_first($maps);

function h(string $value): string
{
    return htmlspecialchars($value, ENT_QUOTES, 'UTF-8');
}
?>
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Human AI script builder</title>
<link rel="stylesheet" href="style.css">
<script src="app.js" defer></script>
</head>
<body>
<main class="shell">
  <header class="hero">
    <p class="eyebrow"><span class="dot"></span>Overwatch 2 Workshop</p>
    <h1>Human AI <span>script builder</span></h1>
    <p class="lede">Pick a map and a team size. Build one .txt file with the map, mode, team limits, and Workshop code. Import the whole file into a new Custom Game with Settings &rarr; Import.</p>
  </header>

  <section class="panel" aria-label="Build a script">
    <form id="build-form" action="build.php" method="post">
      <div class="field">
        <label for="map">Map</label>
        <div class="select-wrap">
          <select id="map" name="map">
<?php foreach ($maps as $slug => $label): ?>
            <option value="<?= h($slug) ?>"<?= $slug === $defaultMap ? ' selected' : '' ?>><?= h($label) ?></option>
<?php endforeach; ?>
          </select>
        </div>
        <p class="hint">The file sets this map, its supported mode, and the team limits.</p>
      </div>

      <fieldset class="field">
        <legend>Team size</legend>
        <div class="choices">
          <label class="choice">
            <input type="radio" name="team_size" value="5" checked>
            <span class="choice-body">
              <span class="choice-title">5v5</span>
              <span class="choice-sub">You + 4 bots vs 5 bots</span>
            </span>
          </label>
          <label class="choice">
            <input type="radio" name="team_size" value="6">
            <span class="choice-body">
              <span class="choice-title">6v6</span>
              <span class="choice-sub">You + 5 bots vs 6 bots</span>
            </span>
          </label>
        </div>
      </fieldset>

      <button id="build" class="btn primary" type="submit">
        <span class="btn-label">Build and save .txt</span>
        <span class="spinner" aria-hidden="true"></span>
      </button>
      <p id="error" class="error" role="alert" hidden></p>
    </form>
  </section>

  <section id="result" class="panel" aria-live="polite" hidden>
    <p class="eyebrow small">Script ready</p>
    <h2 id="result-title"></h2>
    <p id="result-file" class="file"></p>
    <div class="actions">
      <a id="download" class="btn secondary" download>Save .txt again</a>
      <button id="copy" class="btn ghost" type="button">Copy code</button>
    </div>
    <p class="hint">In Overwatch, create a new Custom Game, open Settings, and use Import to paste the whole file. Start the game as host on Team 1. If the download did not start, click Save .txt again.</p>
  </section>

  <footer><?= count($maps) ?> maps, 5v5 and 6v6.</footer>
</main>
</body>
</html>
