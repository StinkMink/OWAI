<?php
declare(strict_types=1);

require __DIR__ . '/maps.php';

$maps = map_catalog();
if (!$maps) {
    http_response_code(500);
    header('Content-Type: text/plain; charset=utf-8');
    exit('No valid map scripts found. Run python3 gen.py --check and upload dist/ (including dist/validation.json) and navmeshes/ next to the web folder.');
}
$defaultMap = isset($maps[DEFAULT_MAP]) ? DEFAULT_MAP : (string) array_key_first($maps);
$report = validation_report();
$checked = 0;
if ($report !== null) {
    foreach ($report['maps'] as $entry) {
        $checked += count($entry['team_sizes'] ?? []);
    }
}
$errors = is_array($report['errors'] ?? null) ? $report['errors'] : [];
$warnings = is_array($report['warnings'] ?? null) ? $report['warnings'] : [];
$notice = '';
$noticeBad = false;
if ($report === null) {
    $notice = 'Validation report is missing or unreadable. Run python3 gen.py --check and upload dist/validation.json.';
    $noticeBad = true;
} elseif ($errors) {
    $first = implode('; ', array_slice($errors, 0, 3));
    if (count($errors) > 3) {
        $first .= '; ...';
    }
    $errorText = count($errors) === 1 ? '1 error' : count($errors) . ' errors';
    $warningText = count($warnings) === 1 ? '1 warning' : count($warnings) . ' warnings';
    if (substr($first, -1) !== '.') {
        $first .= '.';
    }
    $notice = "$checked scripts checked; $errorText, $warningText. $first";
    $noticeBad = true;
} elseif ($warnings) {
    $first = implode('; ', array_slice($warnings, 0, 3));
    if (count($warnings) > 3) {
        $first .= '; ...';
    }
    $warningText = count($warnings) === 1 ? '1 warning' : count($warnings) . ' warnings';
    if (substr($first, -1) !== '.') {
        $first .= '.';
    }
    $notice = "$checked scripts checked; 0 errors, $warningText. $first";
} else {
    $notice = "$checked scripts checked; 0 warnings.";
}
$partialNotice = partial_notice();
if ($partialNotice !== '') {
    $notice .= ($notice !== '' ? ' ' : '') . $partialNotice;
}
$sourceNotice = source_notice();
if ($sourceNotice !== '') {
    $notice .= ($notice !== '' ? ' ' : '') . $sourceNotice;
}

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
<?php $routeStatus = route_status($slug); ?>
            <option value="<?= h($slug) ?>" data-map-label="<?= h($label) ?>" data-route-warning="<?= h(map_warning($slug)) ?>"<?= $slug === $defaultMap ? ' selected' : '' ?>><?= h($label) ?><?= $routeStatus['partial'] ? ' (partial route data)' : '' ?></option>
<?php endforeach; ?>
          </select>
        </div>
        <p class="hint">The file sets this map, its main mode, and the team limits.</p>
        <p id="map-warning" class="warning" role="status" hidden></p>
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
    <p id="result-warning" class="warning" role="status" hidden></p>
    <div class="actions">
      <a id="download" class="btn secondary" download>Save .txt again</a>
      <button id="copy" class="btn ghost" type="button">Copy code</button>
    </div>
    <p class="hint">In Overwatch, create a new Custom Game, open Settings, and use Import to paste the whole file. Start the game as host on Team 1. If the download did not start, click Save .txt again.</p>
  </section>

  <footer>
    <?= count($maps) ?> maps, 5v5 and 6v6.
    <p class="hint<?= $noticeBad ? ' bad' : '' ?>"><?= h($notice) ?></p>
  </footer>
</main>
</body>
</html>
