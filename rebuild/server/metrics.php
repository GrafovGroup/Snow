<?php
/** Snow.ca daily counters. Writes outside the site, without any event-level log. */
declare(strict_types=1);
namespace SnowMetrics;
ini_set('display_errors', '0');
header('Cache-Control: no-store');
header('X-Robots-Tag: noindex, nofollow');

function finish(int $code): void {
    http_response_code($code);
    exit;
}
if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
    header('Allow: POST');
    finish(405);
}
if (($_SERVER['HTTP_ORIGIN'] ?? '') !== 'https://snow.ca' ||
    ($_SERVER['HTTP_HOST'] ?? '') !== 'snow.ca' ||
    ($_SERVER['CONTENT_TYPE'] ?? '') !== 'application/json') finish(403);
if (($_SERVER['HTTP_DNT'] ?? '') === '1' || ($_SERVER['HTTP_SEC_GPC'] ?? '') === '1') finish(204);
$body = file_get_contents('php://input', false, null, 0, 513);
if (!$body || strlen($body) > 512) finish(400);
$record = json_decode($body, true, 4);
if (!is_array($record) || count($record) !== 5) finish(400);
foreach (['path','lang','event','device','topic'] as $key) {
    if (!isset($record[$key]) || !is_string($record[$key])) finish(400);
}
$path = $record['path'];
$event = $record['event'];
if (preg_match('#^/(?:[a-z0-9-]+(?:/[a-z0-9-]+)*)?$#D', $path) !== 1 ||
    !is_file(__DIR__ . $path . '/index.html') ||
    !in_array($record['lang'], ['en','fr'], true) ||
    !in_array($record['device'], ['wide','mobile'], true) ||
    !preg_match('/^(?:view|search|phone|mail|cost|salt|blower|tender|(?:quote|contact|notify)-(?:start|error|success))$/D',$event) ||
    !in_array($record['topic'], explode(',', ',other,__TOPICS__'), true)) finish(400);

// Atomic replacement under a separate lock. Only canonical paths and enumerated
// categories reach disk. Parent directory is the WHC account home.
umask(0077);
$directory = dirname(__DIR__) . '/snow-counts';
if (!is_dir($directory)) @mkdir($directory, 0700);
if (is_link($directory) || !is_dir($directory) || (fileperms($directory) & 0077)) finish(503);
$day = gmdate('Y-m-d');
$file = $directory . '/' . $day . '.json';
$lock = @fopen($directory . '/daily.lock','c');
if (!$lock || !flock($lock, LOCK_EX)) finish(503);
$counts = is_file($file) ? json_decode((string)file_get_contents($file),true) : [];
if (!is_array($counts) || count($counts) >= 50000) finish(503);
$key = implode('|', [$path,$record['lang'],$record['device'],$record['topic'],$event]);
$counts[$key] = ($counts[$key] ?? 0) + 1;
$data = json_encode($counts, JSON_UNESCAPED_SLASHES);
if (!$data || file_put_contents($file.'.tmp', $data) !== strlen($data) ||
    !rename($file.'.tmp', $file)) finish(503);
fclose($lock);
finish(204);
