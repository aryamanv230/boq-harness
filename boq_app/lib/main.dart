import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import 'flutter_tools.dart';
import 'demo_questions.dart';

// CHANGED: the app now talks to the online server on Vercel
const String serverUrl = 'https://boq-harness.vercel.app';

void main() => runApp(const BoqApp());

class BoqApp extends StatelessWidget {
  const BoqApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'BOQ Harness',
      theme: ThemeData(colorSchemeSeed: Colors.indigo),
      home: const ChatScreen(),
    );
  }
}

class ChatScreen extends StatefulWidget {
  const ChatScreen({super.key});

  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> {
  final TextEditingController _input = TextEditingController();
  final ScrollController _scroll = ScrollController();
  final List<String> _log = [];
  bool _busy = false;

  @override
  void dispose() {
    _input.dispose();
    _scroll.dispose();
    super.dispose();
  }

  // Add a line to the screen and scroll to the bottom
  void _addLog(String line) {
    setState(() => _log.add(line));
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scroll.hasClients) {
        _scroll.jumpTo(_scroll.position.maxScrollExtent);
      }
    });
  }

  // Send JSON to the server and get JSON back
  Future<Map<String, dynamic>> _post(String path, Map<String, dynamic> body) async {
    final response = await http.post(
      Uri.parse('$serverUrl$path'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode(body),
    );
    if (response.statusCode != 200) {
      throw Exception('Server error ${response.statusCode}: ${response.body}');
    }
    return jsonDecode(response.body) as Map<String, dynamic>;
  }

  // Runs ONE question through the whole harness. Returns the tools used.
  Future<List<String>> _runQuestion(String question) async {
    _addLog('YOU: $question');

    var result = await _post('/ask', {'question': question});
    _addLog('ROUTER: ${result['route']} -> ${result['model']}');

    // The server paused: run the requested Flutter tools here, then continue
    while (result['status'] == 'need_flutter_tools') {
      final List<Map<String, dynamic>> outputs = [];

      for (final call in result['flutter_calls']) {
        final output = runFlutterTool(
          call['name'],
          Map<String, dynamic>.from(call['arguments']),
        );
        _addLog('APP TOOL: ${call['name']} -> $output');
        outputs.add({'id': call['id'], 'name': call['name'], 'output': output});
      }

      result = await _post('/continue', {
        'model': result['model'],
        'route': result['route'],
        'messages': result['messages'],
        'tools_used': result['tools_used'],
        'results': outputs,
      });
    }

    final List<String> toolsUsed = List<String>.from(result['tools_used']);
    _addLog('TOOLS USED: ${toolsUsed.join(', ')}');
    _addLog('AI: ${result['answer']}');
    _addLog('──────────');
    return toolsUsed;
  }

  // "Ask" button: run the typed question
  Future<void> _ask() async {
    final question = _input.text.trim();
    if (question.isEmpty || _busy) return;
    _input.clear();
    setState(() => _busy = true);
    try {
      await _runQuestion(question);
    } catch (e) {
      _addLog('ERROR: $e');
    } finally {
      setState(() => _busy = false);
    }
  }

  // "Run Demo" button: run all demo questions and print a summary
  Future<void> _runDemo() async {
    if (_busy) return;
    setState(() => _busy = true);

    int usedTool = 0;
    int matchedExpected = 0;
    final List<String> summary = [];

    for (int i = 0; i < demoQuestions.length; i++) {
      final demo = demoQuestions[i];
      _addLog('===== DEMO ${i + 1} / ${demoQuestions.length} =====');

      try {
        final used = await _runQuestion(demo.question);
        final bool hasTool = used.isNotEmpty;
        final bool matches = demo.expectedTools.every((t) => used.contains(t));
        if (hasTool) usedTool++;
        if (matches) matchedExpected++;
        summary.add('Q${i + 1}: ${hasTool ? "PASS" : "FAIL"} | used: ${used.join(", ")} '
            '| expected: ${demo.expectedTools.join(", ")}');
      } catch (e) {
        _addLog('ERROR: $e');
        summary.add('Q${i + 1}: ERROR');
      }

      // small pause so we don't hit the free API's rate limit
      await Future.delayed(const Duration(seconds: 3));
    }

    _addLog('===== DEMO SUMMARY =====');
    for (final line in summary) {
      _addLog(line);
    }
    _addLog('Used at least 1 tool: $usedTool / ${demoQuestions.length}');
    _addLog('Used all expected tools: $matchedExpected / ${demoQuestions.length}');

    setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('BOQ Harness'),
        actions: [
          TextButton.icon(
            onPressed: _busy ? null : _runDemo,
            icon: const Icon(Icons.play_arrow),
            label: Text('Run Demo (${demoQuestions.length} questions)'),
          ),
          const SizedBox(width: 8),
        ],
      ),
      body: Column(
        children: [
          Expanded(
            child: ListView.builder(
              controller: _scroll,
              padding: const EdgeInsets.all(12),
              itemCount: _log.length,
              itemBuilder: (context, i) => Padding(
                padding: const EdgeInsets.symmetric(vertical: 4),
                child: SelectableText(_log[i]),
              ),
            ),
          ),
          if (_busy) const LinearProgressIndicator(),
          Padding(
            padding: const EdgeInsets.all(12),
            child: Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _input,
                    decoration: const InputDecoration(
                      hintText: 'Ask a BOQ question...',
                      border: OutlineInputBorder(),
                    ),
                    onSubmitted: (_) => _ask(),
                  ),
                ),
                const SizedBox(width: 8),
                FilledButton(
                  onPressed: _busy ? null : _ask,
                  child: const Text('Ask'),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}