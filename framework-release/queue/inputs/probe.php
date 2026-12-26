<?php
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Queue;
use App\Jobs\Receipt;
use App\Jobs\EncryptedReceipt;
require 'vendor/autoload.php';
$app = require 'bootstrap/app.php';
$app->make(Illuminate\Contracts\Console\Kernel::class)->bootstrap();
if ($argv[1]==='init') {
    DB::statement('CREATE TABLE receipts(ref text PRIMARY KEY)');
} elseif ($argv[1]==='push') {
    if (DB::table('jobs')->count() !== 0) throw new Exception('unclean queue');
    $plain = $argv[2] === 'plain';
    Queue::push($plain ? new Receipt($argv[2]) : new EncryptedReceipt($argv[2]));
    $raw=json_decode(DB::table('jobs')->value('payload'),true)['data']['command'];
    if ($plain !== str_starts_with($raw,'O:')) throw new Exception('wrong payload form');
} elseif ($argv[1]==='check') {
    $counts = [DB::table('jobs')->count(),DB::table('failed_jobs')->count(),DB::table('receipts')->where('ref',$argv[2])->count()];
    if ($argv[3]!==implode(',',$counts)) throw new Exception('unexpected counts '.implode(',',$counts));
    if ($counts[1] && !str_contains(DB::table('failed_jobs')->value('exception'),'DecryptException')) throw new Exception('not decryption');
    if (isset($argv[4]) && (int) DB::table('jobs')->value('attempts') !== (int) $argv[4]) {
        throw new Exception('unexpected retry number');
    }
    printf("%-17s pending=%d failed=%d receipt=%d\n",$argv[2],...$counts);
} elseif ($argv[1]==='failed-id') {
    // Only this disposable queue has exactly one failed job.
    echo DB::table('failed_jobs')->sole()->uuid;
} elseif ($argv[1]==='reset') {
    DB::statement('TRUNCATE jobs,failed_jobs,receipts');
}
