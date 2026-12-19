import 'dart:convert';
import 'dart:io';

void check(bool valid, String reason) {
  if (!valid) throw StateError(reason);
}

Future<void> main() async {
  final server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
  final endpoint = 'ws://127.0.0.1:${server.port}/private-code/ws';
  final target = {
    'target': 'windows',
    'flutterEnvironment': 'dev',
    'flutterMode': 'profile',
    'status': 'running',
    'vmServiceUri': endpoint,
    'startedAtUtc': '2026-12-19T10:00:00Z',
  };
  final script = Platform.script
      .resolve('flutter_profile_probe.dart')
      .toFilePath();
  Future<Map?> capture(Map changes, {bool reject = false}) async {
    final process = await Process.start(Platform.resolvedExecutable, [
      script,
      '--seconds',
      '1',
      '--hz',
      '100',
      '--device',
      'pilot',
    ]);
    process.stdin.writeln(
      jsonEncode({
        'path': 'C:/portfolio/quiz/app',
        'targets': [
          {...target, ...changes},
        ],
      }),
    );
    await process.stdin.close();
    final out = await process.stdout.transform(utf8.decoder).join();
    final err = await process.stderr.transform(utf8.decoder).join();
    check(!'$out$err'.contains('private-code'), 'Endpoint leaked');
    final code = await process.exitCode;
    if (reject) {
      check(code != 0 && out.isEmpty, 'Invalid session accepted');
      return null;
    }
    check(code == 0 && err.contains('READY'), 'Capture failed: $err');
    return jsonDecode(out) as Map;
  }

  var includeReady = false;
  server.transform(WebSocketTransformer()).listen((socket) {
    socket.listen((raw) {
      final req = jsonDecode(raw as String);
      final result = switch (req['method']) {
        'getVM' => {
          'isolates': [
            {'id': 'isolates/1', 'name': 'main'},
          ],
        },
        'getVMTimeline' => {
          'traceEvents': [
            {'name': 'Framework initialization', 'ts': 1000000},
            {'name': 'Frame', 'ts': 1020000},
            {'name': 'Rasterized first useful frame', 'ts': 1100000},
            if (includeReady)
              {'name': 'ShipGlows.FirstUsefulContent', 'ts': 1250000},
          ],
        },
        'getVMTimelineMicros' => {'timestamp': 3000000},
        _ => <String, dynamic>{},
      };
      socket.add(jsonEncode({'id': req['id'], 'result': result}));
      if (req['method'] != 'getVMTimelineMicros') return;
      for (final (isolate, time, build) in [
        (1, 2999999, 30000),
        (1, 3000000, 10000),
        (1, 3030000, 11000),
        (1, 3050000, 12000),
        (1, 3080000, 13000),
        (2, 3100000, 40000),
        (1, 4000000, 50000),
      ]) {
        socket.add(
          jsonEncode({
            'method': 'streamNotify',
            'params': {
              'streamId': 'Extension',
              'event': {
                'isolate': {'id': 'isolates/$isolate'},
                'kind': 'Extension',
                'extensionKind': 'Flutter.Frame',
                'extensionData': {
                  'startTime': time,
                  'build': build,
                  'raster': time == 3050000 ? 'invalid' : 700,
                  if (time != 3080000) 'elapsed': build + 900,
                },
              },
            },
          }),
        );
      }
    });
  });
  try {
    final row = (await capture({}))!;
    check(
      row['project'] == 'quiz' && row['frames'] == 2,
      'Wrong interval or project',
    );
    check(row['build_p95_ms'] == 11 && row['slow_frames'] == 1, 'Wrong budget');
    check(
      row['first_frame_ms'] == 100 && row['first_useful_ms'] == null,
      'Wrong startup evidence',
    );
    includeReady = true;
    final ready = (await capture({}))!;
    check(
      ready['first_frame_ms'] == 100 && ready['first_useful_ms'] == 250,
      'First usable content must remain distinct from the first frame',
    );
    await capture({'flutterMode': 'debug'}, reject: true);
    await capture({'flutterEnvironment': 'prd'}, reject: true);
    await capture({
      'vmServiceUri': 'ws://example.invalid:99/private-code/ws',
    }, reject: true);
  } finally {
    await server.close(force: true);
  }
}
