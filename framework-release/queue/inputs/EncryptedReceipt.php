<?php
namespace App\Jobs;
use Illuminate\Contracts\Queue\ShouldBeEncrypted;
class EncryptedReceipt extends Receipt implements ShouldBeEncrypted {}
