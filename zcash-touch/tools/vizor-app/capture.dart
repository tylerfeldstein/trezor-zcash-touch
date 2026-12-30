// Shows Vizor's own screens, and sends pictures of them to the test which
// controls the emulated Safe 7. `make-vizor-media.sh` adds this file to Vizor's
// test for hardware wallets, whose stand-ins for the network it uses.

part of 'ledger_speculos_desktop_test.dart';

final _captureKey = GlobalKey();
final _captureUrl = Platform.environment['VIZOR_LEDGER_SPECULOS_UFVK_API_URL']!;

/// The reply comes when the device has reached the matching screen.
Future<void> _shot(WidgetTester tester, String name) async {
  await tester.pump(const Duration(milliseconds: 600));
  final boundary =
      _captureKey.currentContext!.findRenderObject()! as RenderRepaintBoundary;
  final image = await boundary.toImage(pixelRatio: 1.5);
  final data = await image.toByteData(format: ui.ImageByteFormat.png);
  image.dispose();
  final client = HttpClient();
  final request = await client.postUrl(Uri.parse('$_captureUrl/app/$name'));
  final bytes = data!.buffer.asUint8List();
  request.contentLength = bytes.length;
  request.add(bytes);
  final response = request.close();
  var done = false;
  unawaited(response.whenComplete(() => done = true));
  while (!done) {
    await tester.pump(const Duration(milliseconds: 100));
  }
  await (await response).drain<void>();
  client.close();
}

Future<Map<String, dynamic>> _payment() async {
  final client = HttpClient();
  final request = await client.getUrl(Uri.parse('$_captureUrl/payment'));
  final response = await request.close();
  final body = await utf8.decoder.bind(response).join();
  client.close();
  return jsonDecode(body) as Map<String, dynamic>;
}

/// Takes the transaction, and keeps it.
class _CaptureServer extends _AcceptingLightwalletd {
  _CaptureServer(this.branch) : super(chainHeight: 3730000);

  final String branch;

  @override
  Future<service.LightdInfo> getLightdInfo(
    grpc.ServiceCall call,
    service.Empty request,
  ) async => service.LightdInfo(
    chainName: 'main',
    blockHeight: Int64(chainHeight),
    consensusBranchId: branch,
  );
}

/// A made-up price, so that the app shows dollars too.
class _CaptureMarket implements ZecMarketDataSource {
  const _CaptureMarket();

  @override
  Future<ZecMarketData?> fetchMarketData() async =>
      const ZecMarketData(usdPrice: 250, change24hPct: 1.8);
}

/// One entry of the made-up history.
rust_sync.TransactionInfo _entry(
  String kind,
  int amount,
  Duration age, {
  int fee = 2000,
}) {
  final time = BigInt.from(
    DateTime.now().subtract(age).millisecondsSinceEpoch ~/ 1000,
  );
  final sent = kind == 'sent';
  return rust_sync.TransactionInfo(
    txidHex: BigInt.from(amount + age.inMinutes).toRadixString(16) * 12,
    minedHeight: BigInt.from(3730000 - age.inSeconds ~/ 75),
    expiredUnmined: false,
    accountBalanceDelta: sent ? -amount - fee : amount,
    fee: BigInt.from(sent ? fee : 0),
    feeState: sent
        ? rust_sync.TransactionFeeState.known
        : rust_sync.TransactionFeeState.notApplicable,
    blockTime: time,
    isTransparent: false,
    txKind: kind,
    displayAmount: BigInt.from(amount),
    displayPool: 'ironwood',
    activityPool: 'ironwood',
    createdTime: time,
    detailsComplete: true,
    provisional: false,
    effectsSettled: true,
    amountIncludesFee: false,
  );
}

final _history = [
  _entry('received', 150000000, const Duration(hours: 20)),
  _entry('sent', 8500000, const Duration(days: 2, hours: 3)),
  _entry('received', 420000000, const Duration(days: 6)),
  _entry('received', 687000000, const Duration(days: 13)),
];

class _CaptureSync extends SyncNotifier {
  _CaptureSync(this.accountUuid, this.balance, this.payment);

  /// The payment of this recording, once it is sent
  final rust_sync.TransactionInfo payment;

  final String accountUuid;
  final BigInt balance;

  @override
  Future<SyncState> build() async => _state(balance, _history);

  void showPayment() => state = AsyncData(
    _state(balance + BigInt.from(payment.accountBalanceDelta), [
      payment,
      ..._history,
    ]),
  );

  SyncState _state(
    BigInt balance,
    List<rust_sync.TransactionInfo> transactions,
  ) => SyncState(
    accountUuid: accountUuid,
    hasAccountScopedData: true,
    isSyncComplete: true,
    percentage: 1,
    scannedHeight: 3730000,
    chainTipHeight: 3730000,
    ironwoodBalance: balance,
    spendableBalance: balance,
    displaySpendableBalance: balance,
    totalBalance: balance,
    recentTransactions: transactions,
  );

  @override
  Future<void> refreshAfterSend() async {}
}

class _CaptureOnboarding extends ConsumerStatefulWidget {
  const _CaptureOnboarding();

  @override
  ConsumerState<_CaptureOnboarding> createState() => _CaptureOnboardingState();
}

class _CaptureOnboardingState extends ConsumerState<_CaptureOnboarding> {
  late final _router = GoRouter(
    initialLocation: '/welcome',
    routes: [
      ...ref.read(_desktopOnboardingRoutesProvider),
      GoRoute(
        path: '/home',
        builder: (_, _) => const SizedBox(key: ValueKey('capture_home')),
      ),
    ],
  );

  @override
  Widget build(BuildContext context) => MaterialApp.router(
    debugShowCheckedModeBanner: false,
    localizationsDelegates: appLocalizationsDelegates,
    routerConfig: _router,
    builder: (_, child) => AppTheme(data: AppThemeData.dark, child: child!),
  );
}

/// Like the app, except that the account does not name its seed, because the
/// transactions of our tests do not name one either.
LedgerAccountImporter _import(String dbPath) =>
    ({
      required name,
      required account,
      required birthdayHeight,
      required profilePictureId,
    }) => rust_wallet.importHardwareAccount(
      dbPath: dbPath,
      network: 'main',
      name: name,
      ufvkString: account.ufvk,
      seedFingerprint: List.filled(32, 0),
      zip32Index: account.accountIndex,
      birthdayHeight: BigInt.from(birthdayHeight),
      hardwareSignerKind: HardwareSignerKind.ledger.name,
    );

Future<void> _capture(WidgetTester tester) async {
  // In memory, because an app which is signed locally cannot use the keychain
  FlutterSecureStorage.setMockInitialValues({});
  await tester.binding.setSurfaceSize(const Size(1120, 760));
  final payment = await _payment();
  final directory = await Directory.systemTemp.createTemp('vizor-capture.');
  final dbPath = '${directory.path}/wallet.db';

  // 1. Add the device
  await tester.pumpWidget(
    RepaintBoundary(
      key: _captureKey,
      child: ProviderScope(
        key: const ValueKey('capture_onboarding'),
        overrides: [
          appBootstrapProvider.overrideWithValue(AppBootstrapState.empty),
          appSecurityProvider.overrideWith(
            _LedgerFirstAccountSecurityNotifier.new,
          ),
          syncProvider.overrideWith(() => _FakeSyncNotifier('')),
          ledgerTargetPlatformProvider.overrideWithValue(defaultTargetPlatform),
          ledgerOperationCancellerProvider.overrideWithValue(() async {}),
          ledgerAccountImporterProvider.overrideWithValue(_import(dbPath)),
          rpcEndpointFailoverProvider.overrideWith(
            _LedgerOnboardingRpcFailoverNotifier.new,
          ),
        ],
        child: const _CaptureOnboarding(),
      ),
    ),
  );
  await tester.pumpAndSettle();
  await tester.tap(find.byKey(const ValueKey('welcome_import_wallet_button')));
  await tester.pumpAndSettle();
  await tester.tap(find.byKey(const ValueKey('desktop_import_hardware_card')));
  await tester.pumpAndSettle();
  await _shot(tester, 'app-pick-ledger');
  await tester.tap(find.byKey(const ValueKey('desktop_hardware_ledger_card')));
  await tester.pumpAndSettle();
  await _shot(tester, 'app-connect');
  await tester.tap(find.byKey(const ValueKey('ledger_connect_button')));
  await tester.pump(const Duration(seconds: 1));
  await _shot(tester, 'app-approve');
  await _pumpUntil(
    tester,
    () =>
        tester.any(find.byKey(const ValueKey('import_birthday_submit_button'))),
    description: 'approval of the viewing key',
    timeout: const Duration(minutes: 1),
  );
  await tester.pumpAndSettle();
  await tester.tap(find.text('Enter the block height'));
  await tester.pumpAndSettle();
  await tester.enterText(find.byType(TextField), '3300000');
  await tester.pump();
  await tester.tap(find.byKey(const ValueKey('import_birthday_submit_button')));
  await tester.pumpAndSettle();
  await tester.enterText(
    find.byKey(const ValueKey('customise_account_name_field')),
    'Safe 7',
  );
  await tester.pump();
  await _shot(tester, 'app-name');
  await tester.tap(
    find.byKey(const ValueKey('customise_account_finish_button')),
  );
  await tester.pumpAndSettle();
  for (final field in ['password_field', 'confirm_field']) {
    await tester.enterText(
      find.byKey(ValueKey('set_password_$field')),
      'Capture1!',
    );
  }
  await tester.pump();
  await tester.tap(find.byKey(const ValueKey('set_password_submit_button')));
  await _pumpUntil(
    tester,
    () => tester.any(find.byKey(const ValueKey('capture_home'))),
    description: 'the new account',
    timeout: const Duration(minutes: 1),
  );

  // 2. The wallet, with the account that was just added
  final account = (await rust_wallet.listAccounts(
    dbPath: dbPath,
    network: 'main',
  )).single;
  final address = await rust_wallet.getUnifiedAddress(
    dbPath: dbPath,
    network: 'main',
    accountUuid: account.uuid,
  );
  final lightwalletd = _CaptureServer(payment['branch'] as String);
  await lightwalletd.start();
  final review = SendReviewArgs(
    proposalId: BigInt.one,
    sendFlowId: 'capture',
    proposalAccountUuid: account.uuid,
    address: payment['address'] as String,
    addressType: 'unified',
    amountZatoshi: BigInt.from(payment['amount'] as int),
    feeZatoshi: BigInt.from(payment['fee'] as int),
    needsSaplingParams: false,
    memo: payment['memo'] as String,
  );
  await tester.pumpWidget(
    RepaintBoundary(
      key: _captureKey,
      child: buildZcashWalletApp(
        bootstrap: AppBootstrapState(
          initialLocation: '/home',
          initialAccountState: AccountState(
            accounts: [
              AccountInfo(
                uuid: account.uuid,
                name: account.name,
                order: 0,
                isHardware: true,
                hardwareSignerKind: HardwareSignerKind.ledger,
                zip32AccountIndex: 0,
                ledgerLastTransport: LedgerConnectionTransport.usb,
              ),
            ],
            activeAccountUuid: account.uuid,
            activeAddress: address,
          ),
          initialSyncSnapshot: AppSyncSnapshot.empty,
          network: 'main',
          rpcEndpointConfig: RpcEndpointConfig(
            networkName: 'main',
            lightwalletdUrl: lightwalletd.url,
            presetId: kCustomRpcEndpointPresetId,
          ),
          themeMode: ThemeMode.dark,
          privacyModeEnabled: false,
          isPasswordConfigured: true,
          isUnlocked: true,
          passwordRotationRecoveryFailed: false,
        ),
        overrides: [
          networkPrivacyProvider.overrideWith(
            _DirectNetworkPrivacyNotifier.new,
          ),
          syncProvider.overrideWith(
            () => _CaptureSync(
              account.uuid,
              BigInt.from(payment['balance'] as int),
              _entry('sent', payment['amount'] as int, Duration.zero),
            ),
          ),
          addressBookRepositoryProvider.overrideWithValue(
            _EmptyAddressBookRepository(),
          ),
          zecMarketDataSourceProvider.overrideWithValue(
            const _CaptureMarket(),
          ),
          zecMarketDataCacheProvider.overrideWithValue(
            _MemoryMarketDataCache(),
          ),
          ledgerTargetPlatformProvider.overrideWithValue(defaultTargetPlatform),
          ledgerWalletDbPathProvider.overrideWithValue(() async => dbPath),
          ledgerOperationCancellerProvider.overrideWithValue(() async {}),
          ledgerSendBasePcztCreatorProvider.overrideWithValue(
            ({
              required dbPath,
              required lightwalletdUrl,
              required network,
              required proposalId,
              required sendFlowId,
            }) async => base64Decode(payment['pczt'] as String),
          ),
          ledgerSignedOperationServiceProvider.overrideWithValue(
            RustLedgerSignedOperationService(
              network: 'main',
              lightwalletdUrl: lightwalletd.url,
              loadWalletDbPath: () async => dbPath,
            ),
          ),
        ],
      ),
    ),
  );
  Future<void> settle() async {
    for (var i = 0; i < 20; i++) {
      await tester.pump(const Duration(milliseconds: 100));
    }
  }

  GoRouter router() =>
      GoRouter.of(tester.element(find.byType(Scaffold).first));
  await settle();
  await _shot(tester, 'app-home');
  router().go('/receive');
  await settle();
  await _shot(tester, 'app-receive');

  // 3. Send
  router().go('/send');
  await settle();
  await tester.enterText(
    find.byKey(const ValueKey('send_address_field')),
    payment['address'] as String,
  );
  await settle();
  await tester.enterText(
    find.byKey(const ValueKey('send_amount_field')),
    '0.2',
  );
  await settle();
  await tester.tap(find.byKey(const ValueKey('send_add_memo_card')));
  await settle();
  await tester.enterText(
    find.byKey(const ValueKey('send_memo_field')),
    payment['memo'] as String,
  );
  await settle();
  await _shot(tester, 'app-send');
  router().go('/send/review?flow=capture', extra: review);
  await settle();
  await _shot(tester, 'app-review');
  await tester.tap(find.byKey(const ValueKey('send_confirm_button')));
  await _pumpUntil(
    tester,
    () => tester.any(_ledgerReviewPrompt()),
    description: 'request to check the device',
    timeout: const Duration(minutes: 1),
  );
  await _shot(tester, 'app-sign');
  await _pumpUntil(
    tester,
    () => tester.any(find.byKey(const ValueKey('send_status_completed'))),
    description: 'sent transaction',
    timeout: const Duration(minutes: 1),
  );
  expect(lightwalletd.sendTransactionCount, 1);
  await settle();
  await _shot(tester, 'app-sent');
  final container = ProviderScope.containerOf(
    tester.element(find.byType(Scaffold).first),
  );
  (container.read(syncProvider.notifier) as _CaptureSync).showPayment();
  router().go('/home');
  await settle();
  await _shot(tester, 'app-done');
  await lightwalletd.stop();
}
