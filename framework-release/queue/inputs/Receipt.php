<?php
namespace App\Jobs;
use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Support\Facades\DB;
class Receipt implements ShouldQueue {
    public function __construct(public string $ref) {}
    public function handle(): void {
        DB::table('receipts')->insert(['ref' => $this->ref]);
    }
}
