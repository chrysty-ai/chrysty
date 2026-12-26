// The robot of c.test.ts: a real program, asked things through a pretend line.
#include <Chrysty.h>

#include <atomic>
#include <chrono>
#include <clocale>
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#include <thread>

static void rest(int ms) { std::this_thread::sleep_for(std::chrono::milliseconds(ms)); }
static void say(const std::string& words) {
  std::printf("%s\n", words.c_str());
  std::fflush(stdout);
}

static int runs(int count, char** given) {
  const std::string mode = count > 1 ? given[1] : "";
  std::atomic<int> level(82);
  // A program set to French writes 0,5 and reads 0,5: the line must never see it.
  if (!std::setlocale(LC_ALL, "fr-FR")) std::setlocale(LC_ALL, "fr_FR.UTF-8");

  if (mode == "closed by another thread") {
    // Whoever closes it waits for its end, while the program takes it away: again and again, so that a crash shows.
    for (int i = 0; i < 40; i++) {
      std::unique_ptr<chrysty::Product> one(new chrysty::Product("A home robot with wheels"));
      one->log(nullptr);
      chrysty::Product* it = one.get();
      std::thread closing([it, i] { rest(5 + i % 20); it->close(); });
      one->start();
      one.reset();
      closing.join();
    }
    say("forty times");
    return 0;
  }

  // What its loudspeaker was given: how many samples, and the last of them.
  std::atomic<long> played(0), last(0);
  std::atomic<int> uses(0), clashes(0);  // of the one port that both are on

  chrysty::Product robot("A home robot with wheels");
  if (mode == "talks" || mode == "a speakerphone") {
    // Somebody speaks all the time.
    robot.hears([&](int16_t* sound, size_t count) {
      if (uses++) clashes++;
      rest(20);
      for (size_t i = 0; i < count; i++) sound[i] = 5000;
      uses--;
      return count;
    }, mode == "a speakerphone");
    robot.speaks([&](const int16_t* sound, size_t count) {
      if (uses++) clashes++;
      played += static_cast<long>(count), last = sound[count - 1];
      uses--;
    });
    robot.face([](const std::string& does, const std::string& feels) { say("its face: " + does + ", " + feels); });
  }
  // The first dot of its screen and the one in the middle, each time one of them is another color.
  unsigned dots_now[2] = {1, 1};
  if (mode == "a screen") robot.face(120, 90, [&](const uint16_t* dots, int y, int rows) {
    const unsigned first = y == 0 ? dots[0] : dots_now[0], middle = y <= 45 && y + rows > 45 ? dots[(45 - y) * 120 + 60] : dots_now[1];
    if (y + rows > 45 && (first != dots_now[0] || middle != dots_now[1])) {
      char words[40];
      std::snprintf(words, sizeof words, "its screen: %04x %04x", first, middle);
      say(words);
    }
    dots_now[0] = first, dots_now[1] = middle;
  });
  if (mode == "a deaf one") robot.hears([](int16_t*, size_t) { return 0; }).speaks([](const int16_t*, size_t) {});
  if (mode == "its computer's") robot.hears().speaks();
  if (mode == "the arm") robot.program("the arm");
  if (mode == "in silence") robot.log(nullptr);
  if (mode == "my own log") robot.log([](const std::string& words) { say("my log: " + words); });
  if (mode == "a wrong name") robot.can("goTo", "Go", [] {});
  if (mode == "a wrong kind") robot.can("go", "Go", {"room:string"}, [] {});

  robot.can("drive", "Drive to a room", {"room:text", "slowly:yes/no?", "speed:number?"}, [](chrysty::Call& call) {
    say(std::string("drive ") + call.text("room") + (call.yes("slowly") ? " slowly" : "") + (call.number("speed") == 0.5 ? " at 0.5" : "") + (call.given("other") ? " other" : ""));
    return "arrived";
  });
  robot.can("open_door", "Open the front door", [] { throw std::runtime_error("the lock is stuck"); }).risky().moves(false).limit(5);
  robot.can("echo", "Say it again", {"words"}, [](chrysty::Call& call) { return call.text("words"); }).moves(false);
  robot.can("count", "How many rooms", [] { return 4; }).moves(false);
  robot.can("make", "Make a drink: espresso, latte or hot water", {"drink: espresso | latte|hot_water", "side:Left|right?"}, [](chrysty::Call& call) {
    return (call.text("drink") == "latte" ? "with milk: " : "") + call.text("drink") + "/" + call.text("side");
  }).moves(false);
  robot.can("tilt", "Tilt by 30 or 60 degrees", {"degrees:30|60"}, [](chrysty::Call& call) { return call.number("degrees") + 1; }).moves(false);
  robot.can("hello", "Say hello", [] { rest(2600); }).risky(false).moves(false);
  robot.can("go", "Go to a place", {"place:text"}, [](chrysty::Call& call) {
    say(std::string("to the ") + call.text("place"));
    rest(300);
    say(std::string("at the ") + call.text("place"));
  });
  robot.can("around", "Drive around", [](chrysty::Call& call) {
    while (!call.stopping()) rest(5);
    say("it ended");
  }).limit(1);

  robot.reads("battery", "Battery left, in %", [&] { return level.load(); }, 0.2);
  robot.reads("noisy", "Its sensor", []() -> double { throw std::runtime_error("not plugged in"); }, 0.2);
  robot.reads("speed", "Its speed, in m/s", [] { return 0.5; });
  robot.reads("room", "Where it is", [] { return std::string("caf\xC3\xA9 \xF0\x9F\xA4\x96 \xE9"); });
  robot.reads("docked", "On its dock", [] { return true; });
  // What its camera gives, by what the test typed: a number of KB, or none.
  robot.sees([&]() -> std::string {
    const int size = level.load();
    if (size == 1) throw std::runtime_error("the lens is covered");
    if (size == 2) return "";
    if (size == 3) return "hello, no photo at all";
    if (size == 450) rest(1400);  // a slow camera
    std::string photo = "\xFF\xD8\xFF\xE0";
    for (int i = 0; i < size * 1024 - 4; i++) photo += static_cast<char>(i * 7);
    return photo;
  });
  if (mode == "its computer's") robot.sees();
  robot.tells("stuck", "It can't move any more");
  robot.onStop([](const char* why) { say(std::string("stop: ") + why); });
  robot.onUnclaimed([](const std::string& code) { say(code.empty() ? "it has an owner" : "its code: " + code); });

  // What the test types.
  std::thread([&] {
    std::string line;
    while (std::getline(std::cin, line)) {
      if (!line.empty() && line.back() == '\r') line.pop_back();
      if (line == "close") robot.close();
      else if (line == "moving") robot.moving();
      else if (line == "at rest") robot.moving(false);
      else if (line == "reset") say(robot.reset() ? "given back" : "not given back");
      else if (line == "talk") robot.talk();
      else if (line == "played") say("played " + std::to_string(played.load()) + ", " + std::to_string(last.load())), played = 0;
      else if (line == "clashes") say("clashes " + std::to_string(clashes.load()));
      else if (line == "stuck") robot.happened("stuck", "{\"where\": \"hallway\"}");
      else if (line == "badly said") robot.happened("stuck", "{where: hallway}");
      else if (line == "shaking") {
        const auto from = std::chrono::steady_clock::now();
        int tilt = 0;
        while (std::chrono::steady_clock::now() - from < std::chrono::seconds(1)) robot.now("tilt", ++tilt), rest(1);
        say("tilt " + std::to_string(tilt));
      } else level = std::atoi(line.c_str());
    }
  }).detach();

  if (mode == "a loop of its own") {
    if (!robot.startInBackground()) return 1;
    while (!robot.connected()) rest(5);
    say("its own loop, as " + robot.name());
    rest(300);
    robot.close();
    say(robot.connected() ? "still there" : "closed");
    return 0;
  }
  if (robot.start()) say("over");
  else say("why: " + robot.why());
  return 0;
}

// The thread above still waits for what the test types. On Linux, a program that ends the usual way waits for that thread.
int main(int count, char** given) { std::_Exit(runs(count, given)); }
