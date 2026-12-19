import 'dart:async';
import 'dart:convert';
import 'dart:io';

/// Local, dependency-free sampler for a managed Flutter Windows profile run.
/// The VM endpoint is read from `s status` and is never emitted.
Future<void> main(List<String> args) async {
  try {
    final options = _Options.parse(args);
    final status = await _readStatus();
    final session = _profileSession(status);
    final projectPath = Directory(status['path'] as String);
    final parts = projectPath.uri.pathSegments
        .where((p) => p.isNotEmpty)
        .toList();
    final project = parts.last == 'app' ? parts[parts.length - 2] : parts.last;
    final launch = DateTime.parse(
      session['startedAtUtc'] ?? session['startTimeUtc'],
    ).microsecondsSinceEpoch.toString();
    final uri = Uri.parse(session['vmServiceUri'] as String);
    final client = _LocalClient();
    try {
      final socket = await WebSocket.connect(
        uri.toString(),
        customClient: client,
      ).timeout(const Duration(seconds: 6));
      final vm = _Vm(socket);
      try {
        final info = await vm.call('getVM');
        final isolates = (info['isolates'] as List).whereType<Map>().where(
          (item) => item['isSystemIsolate'] != true,
        );
        final main =
            isolates.where((i) => i['name'] == 'main').firstOrNull ??
            (isolates.length == 1 ? isolates.single : null);
        if (main == null)
          throw const _ProbeError('Cannot identify the main isolate.');
        final isolateId = main['id'] as String;
        final timeline = await vm.call('getVMTimeline');
        final events = (timeline['traceEvents'] as List).whereType<Map>();
        final firstTimeline = _elapsed(events, 'Rasterized first useful frame');
        final usefulTimeline = _elapsed(events, 'ShipGlows.FirstUsefulContent');
        final frames = <_Frame>[];
        await vm.call('streamListen', {'streamId': 'Extension'});
        final origin =
            (await vm.call('getVMTimelineMicros'))['timestamp'] as int;
        final duration = Duration(seconds: options.seconds);
        final end = origin + duration.inMicroseconds;
        final subscription = vm.events.listen((event) {
          final isolate = event['isolate'];
          if (event['extensionKind'] != 'Flutter.Frame' ||
              isolate is! Map ||
              isolate['id'] != isolateId) {
            return;
          }
          final data = event['extensionData'];
          if (data is! Map<String, dynamic>) return;
          final ts = data['startTime'];
          if (ts is! int || ts < origin || ts >= end) return;
          final frame = _Frame.from(data);
          if (frame != null) frames.add(frame);
        });
        final start = DateTime.now().toUtc();
        stderr.writeln('READY');
        // Timings are batched. Accept late delivery but only within VM time bounds.
        await Future<void>.delayed(
          duration + const Duration(milliseconds: 350),
        );
        await subscription.cancel();
        await vm.call('getVersion');
        if (frames.isEmpty)
          throw const _ProbeError(
            'No Flutter.Frame samples arrived during the measurement window.',
          );
        final budget = 1000000 / options.hz;
        final build = frames.map((f) => f.build).toList()..sort();
        final raster = frames.map((f) => f.raster).toList()..sort();
        final spans = frames.map((f) => f.span).toList()..sort();
        final output = <String, Object?>{
          'schema': 'shipglows.flutter.sample.v1',
          'mode': 'profile',
          'platform': 'windows',
          'device': options.device,
          'scenario': options.scenario,
          'hz': options.hz,
          'measured_at': start.toIso8601String(),
          'launch_id': launch,
          'first_frame_ms': firstTimeline == null ? null : firstTimeline / 1000,
          'first_useful_ms': usefulTimeline == null
              ? null
              : usefulTimeline / 1000,
          'frames': frames.length,
          'slow_frames': frames
              .where((f) => f.build > budget || f.raster > budget)
              .length,
          'build_p95_ms': _p95(build) / 1000,
          'raster_p95_ms': _p95(raster) / 1000,
          'span_p95_ms': _p95(spans) / 1000,
          'duration_ms': duration.inMilliseconds,
          'project': project,
        };
        stdout.writeln(jsonEncode(output));
      } finally {
        await socket.close();
      }
    } finally {
      client.close(force: true);
    }
  } on _ProbeError catch (e) {
    stderr.writeln('ERROR: ${e.message}');
    exitCode = 2;
  } catch (_) {
    stderr.writeln(
      'ERROR: Flutter profile probe failed safely. Check the managed session and VM service.',
    );
    exitCode = 2;
  }
}

class _Options {
  _Options(this.seconds, this.hz, this.scenario, this.device);
  final String scenario, device;
  final int seconds, hz;
  static _Options parse(List<String> args) {
    final values = <String, String>{};
    for (var i = 0; i < args.length; i += 2) {
      if (i + 1 >= args.length ||
          !{'--seconds', '--hz', '--scenario', '--device'}.contains(args[i]))
        throw const _ProbeError('Invalid arguments.');
      values[args[i]] = args[i + 1];
    }
    final seconds = int.tryParse(values['--seconds'] ?? '5');
    final hz = int.tryParse(values['--hz'] ?? '60');
    final scenario = values['--scenario'] ?? 'manual';
    final device = values['--device'] ?? 'windows';
    if (seconds == null ||
        seconds < 1 ||
        seconds > 3600 ||
        hz == null ||
        hz < 1 ||
        hz > 1000 ||
        !RegExp(r'^[a-z0-9][a-z0-9_-]{0,63}$').hasMatch(scenario) ||
        !RegExp(r'^[a-z0-9][a-z0-9_-]{0,63}$').hasMatch(device))
      throw const _ProbeError('Invalid measurement values.');
    return _Options(seconds, hz, scenario, device);
  }
}

Future<Map<String, dynamic>> _readStatus() async {
  try {
    return Map<String, dynamic>.from(
      jsonDecode(await stdin.transform(utf8.decoder).join()) as Map,
    );
  } catch (_) {
    throw const _ProbeError('Managed session status was not valid JSON.');
  }
}

Map<String, dynamic> _profileSession(Map<String, dynamic> status) {
  final targets = status['targets'] ?? status['sessions'] ?? [status];
  final sessions = (targets as List).whereType<Map<String, dynamic>>().where(
    (s) =>
        (s['target'] ?? s['flutterDevice']) == 'windows' &&
        s['flutterEnvironment'] == 'dev' &&
        s['flutterMode'] == 'profile' &&
        s['status'] == 'running',
  );
  if (sessions.length != 1) {
    throw const _ProbeError(
      'Expected one managed Windows development profile.',
    );
  }
  final session = sessions.single;
  final uri = Uri.parse(session['vmServiceUri'] as String);
  if (uri.scheme != 'ws' ||
      !uri.hasPort ||
      uri.userInfo.isNotEmpty ||
      !{'127.0.0.1', '::1', 'localhost'}.contains(uri.host)) {
    throw const _ProbeError('Expected a local VM service.');
  }
  return session;
}

// WebSocket.connect uses openUrl for its handshake. Never redirect the local URL.
class _LocalClient implements HttpClient {
  final _client = HttpClient()..findProxy = (_) => 'DIRECT';
  @override
  Future<HttpClientRequest> openUrl(String method, Uri url) async {
    final request = await _client.openUrl(method, url);
    request.followRedirects = false;
    return request;
  }

  @override
  void close({bool force = false}) => _client.close(force: force);
  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

int? _elapsed(Iterable<Map> events, String name) {
  int? first(String key) {
    final times =
        events
            .where((e) => e['name'] == key && e['ph'] != 'E')
            .map((e) => e['ts'])
            .whereType<int>()
            .toList()
          ..sort();
    return times.firstOrNull;
  }

  final origin = first('Framework initialization');
  final marker = first(name);
  if (origin == null || marker == null || marker < origin) return null;
  return marker - origin;
}

double _p95(List<int> sorted) =>
    sorted[((sorted.length * .95).ceil() - 1).clamp(0, sorted.length - 1)]
        .toDouble();

class _Frame {
  _Frame(this.build, this.raster, this.span);
  final int build, raster, span;
  static _Frame? from(Map<String, dynamic> d) {
    final b = d['build'], r = d['raster'], s = d['elapsed'];
    if (b is! int || r is! int || s is! int || b < 0 || r < 0 || s < 0) {
      return null;
    }
    return _Frame(b, r, s);
  }
}

class _Vm {
  _Vm(this.socket) {
    socket.listen(_receive, onError: (Object _) {}, onDone: () {});
  }
  final WebSocket socket;
  final _events = StreamController<Map<String, dynamic>>.broadcast();
  final _pending = <int, Completer<Map<String, dynamic>>>{};
  int _id = 0;
  Stream<Map<String, dynamic>> get events => _events.stream;
  Future<Map<String, dynamic>> call(
    String method, [
    Map<String, Object?> params = const {},
  ]) {
    final id = ++_id, c = Completer<Map<String, dynamic>>();
    _pending[id] = c;
    socket.add(
      jsonEncode({
        'jsonrpc': '2.0',
        'id': id,
        'method': method,
        'params': params,
      }),
    );
    return c.future.timeout(const Duration(seconds: 5));
  }

  void _receive(dynamic raw) {
    if (raw is! String) return;
    final Object? message;
    try {
      message = jsonDecode(raw);
    } on FormatException {
      return;
    }
    if (message is! Map<String, dynamic>) return;
    final id = message['id'];
    if (id is int) {
      final pending = _pending.remove(id);
      if (pending == null) return;
      final result = message['result'];
      if (message['error'] != null || result is! Map<String, dynamic>) {
        pending.completeError(const _ProbeError('VM service request failed.'));
      } else {
        pending.complete(result);
      }
    } else if (message['method'] == 'streamNotify') {
      final params = message['params'];
      if (params is! Map || params['streamId'] != 'Extension') return;
      final event = params['event'];
      if (event is Map<String, dynamic>) _events.add(event);
    }
  }
}

class _ProbeError implements Exception {
  const _ProbeError(this.message);
  final String message;
}
