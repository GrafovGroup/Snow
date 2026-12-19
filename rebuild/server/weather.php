<?php
/** Public, read-only GeoMet forecast cache. No postal codes or addresses. */
declare(strict_types=1);
namespace SnowWeather;

ini_set('display_errors', '0');
header('Content-Type: application/json; charset=UTF-8');
header('X-Robots-Tag: noindex, nofollow');
header('X-Content-Type-Options: nosniff');
header('Cache-Control: no-store');

function fail(int $status): void {
    http_response_code($status);
    echo '{"error":"unavailable"}';
    exit;
}

function output(string $json, int $age): void {
    header('Cache-Control: public, max-age=' . max(0, 300 - $age));
    echo $json;
    exit;
}

function valid(string $data, string $identifier): bool {
    $item = json_decode($data, true, 64);
    return isset($item['properties']['lastUpdated'], $item['properties']['forecastGroup'])
        && ($item['properties']['identifier'] ?? '') === $identifier;
}

function retrieve(string $identifier): string {
    $url = 'https://api.weather.gc.ca/collections/citypageweather-realtime/items/' . $identifier . '?f=json';
    $agent = 'Snow.ca weather dashboard (https://snow.ca/contact)';
    if (function_exists('curl_init')) {
        $client = curl_init($url);
        if (!$client) return '';
        curl_setopt_array($client, [
            CURLOPT_USERAGENT => $agent, CURLOPT_RETURNTRANSFER => true, CURLOPT_TIMEOUT => 6,
            CURLOPT_CONNECTTIMEOUT => 3, CURLOPT_FOLLOWLOCATION => false, CURLOPT_FAILONERROR => true,
            CURLOPT_ENCODING => '', CURLOPT_SSL_VERIFYHOST => 2, CURLOPT_SSL_VERIFYPEER => true
        ]);
        $data = curl_exec($client);
        return is_string($data) && curl_getinfo($client, CURLINFO_RESPONSE_CODE) === 200 ? $data : '';
    }
    if (!in_array('https', stream_get_wrappers(), true)) return '';
    $context = stream_context_create(['http' => [
        'user_agent' => $agent, 'timeout' => 6, 'follow_location' => 0,
    ], 'ssl' => ['verify_peer' => true, 'verify_peer_name' => true]]);
    return (string) @file_get_contents($url, false, $context, 0, 524288);
}

if (!in_array($_SERVER['REQUEST_METHOD'] ?? '', ['GET', 'HEAD'], true)) {
    header('Allow: GET, HEAD');
    fail(405);
}
$city = $_GET['city'] ?? '';
$stations = json_decode((string) @file_get_contents(__DIR__ . '/weather-stations.json'), true);
if (!is_array($stations)) fail(503);
if (!is_string($city) || !isset($stations[$city]['id'])) fail(404);
$id = $stations[$city]['id'];
if (!preg_match('/^[a-z]{2}-[a-z0-9]{1,5}$/D', $id)) fail(503);

// One five-minute cache entry per ECCC station, shared between languages.
umask(0077);
$dir = sys_get_temp_dir() . '/snow-weather-' . substr(hash('sha256', __DIR__), 0, 16);
if (!is_dir($dir)) @mkdir($dir, 0700);
if (is_link($dir) || !is_dir($dir) || (fileperms($dir) & 0077)) fail(503);
$file = $dir . '/' . $id . '.json';
if (is_link($file)) fail(503);
$handle = @fopen($file, 'c+b');
if (!$handle || !flock($handle, LOCK_EX)) fail(503);
$stamp = fstat($handle)['mtime'];
$age = time() - $stamp;
$cached = (string)stream_get_contents($handle, 524288);
if ($cached && $age >= 0 && $age < 300) {
    if ($cached === '-') fail(503);
    if (valid($cached, $id)) output($cached, $age);
}
$data = retrieve($id);
if (!$data || strlen($data) > 524288 || !valid($data, $id)) $data = '-';
rewind($handle);
ftruncate($handle, 0);
fwrite($handle, $data);
fclose($handle);
if ($data === '-') fail(503);
output($data, 0);
