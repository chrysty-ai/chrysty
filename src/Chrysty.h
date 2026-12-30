// Chrysty for C and C++: the few lines that connect your robot or your device to Chrysty.
//
//   #include <Chrysty.h>
//
//   int main() {
//     chrysty::Product robot("A home robot with wheels and a camera");
//
//     robot.can("drive", "Drive to a room: kitchen, living room or bedroom", {"room"}, [&](chrysty::Call& call) {
//       wheels.goTo(call.text("room"));                              // your own code
//     });
//     robot.reads("battery", "Battery left, in %", [&] { return power.level(); });
//     robot.sees();                                                  // its camera, its microphone, its loudspeaker:
//     robot.hears();                                                 // people talk with it
//     robot.speaks();
//     robot.onStop([&] { wheels.stop(); });                          // someone pressed Stop, or the connection was lost
//
//     robot.start();
//   }
//
// Another camera, microphone or loudspeaker, on any hardware: sees, hears and speaks take your own function.
//
// In C, the same words: chrysty_product, chrysty_can, chrysty_reads, chrysty_sees, chrysty_on_stop, chrysty_start
// (a whole program: https://intelligence.chrysty.dev/docs/c).
//
// Two files to add to your project, and nothing to install: this one and chrysty.c. C99 or C++11, on Linux, macOS,
// Windows and the ESP32 chips. Your functions run one at a time, on a thread of their own, and the readings on another
// one: when both use the same serial port, put a lock around it.
//
// On a small chip (an ESP32, with Arduino) the words are the same. It needs its Wi-Fi, and a code from the Studio.
// start() comes back at once there, and loop() stays yours:
//
//   #include <WiFi.h>
//   #include <Chrysty.h>
//
//   chrysty::Product lamp("A bedside lamp");                         // outside of setup(): it lives as long as the lamp
//
//   void setup() {
//     Serial.begin(115200);
//     WiFi.begin("my wifi", "my password");
//     lamp.can("light", "Set its light, from 0 (off) to 255", {"level:number"}, [](chrysty::Call& call) {
//       analogWrite(LIGHT, call.number("level"));
//     }).moves(false);
//     lamp.code("YOUR-CODE");
//     lamp.start();
//   }
//   void loop() {}
//
// Chrysty is never the part that keeps a product safe: while something that moves runs, it is stopped after two seconds
// without news from the line, and every onStop is called.
#ifndef CHRYSTY_H
#define CHRYSTY_H

#define CHRYSTY_VERSION "1.0.2"

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct Chrysty Chrysty;          // your product
typedef struct ChrystyCall ChrystyCall;  // something it was asked to do

// Your product. `about`: what it is, in a sentence.
Chrysty *chrysty_product(const char *about);

// --- What you write, before chrysty_start ---

// Something it can do. `name`: small letters, digits and _ ("drive"). `about`: what it does, in a sentence: Chrysty
// reads it to choose. `args`: what it needs, by name ("room"), each with its kind when you want it checked:
// "room:text, speed:number?, slowly:yes/no?" (a "?" when it can be left out); NULL when it needs nothing. One of a few
// values: "drink:espresso|latte|hot_water", and your function never gets another one.
void chrysty_can(Chrysty *product, const char *name, const char *about, const char *args, void (*run)(ChrystyCall *call, void *data), void *data);
// About one of them: 1, it is always asked first; 0, never. (Not said: Chrysty reads your sentence and decides.)
void chrysty_risky(Chrysty *product, const char *can, int risky);
// 0 for what may go on when the connection is lost: a light, a song, a lock. The rest is stopped then.
void chrysty_moves(Chrysty *product, const char *can, int moves);
// The seconds it may take (30, at most 600).
void chrysty_limit(Chrysty *product, const char *can, int seconds);

// Something it knows. `look` is asked every two seconds; what it returns is sent when it changes. NAN: nothing.
void chrysty_reads(Chrysty *product, const char *name, const char *about, double (*look)(void *data), void *data);
void chrysty_reads_text(Chrysty *product, const char *name, const char *about, const char *(*look)(void *data), void *data);
void chrysty_reads_yes_no(Chrysty *product, const char *name, const char *about, int (*look)(void *data), void *data);
// About one of them: the seconds between two looks (2).
void chrysty_every(Chrysty *product, const char *reads, double seconds);

// What its camera sees. `look` takes a photo and gives it with chrysty_photo. It is asked for one only when an answer
// needs it ("what is this?"), also while something else runs, and only that photo leaves your product. NULL: the camera
// of this computer (not on a chip).
void chrysty_sees(Chrysty *product, void (*look)(ChrystyCall *call, void *data), void *data);

// Its microphone and its loudspeaker: with both, people talk with it (chrysty_talk). NULL: those of this computer (not on
// a chip). Sound is 16 bits, 16,000 samples a second, one channel, both ways.
//   listen   puts at most `count` samples in `sound`, and returns how many. It may wait for them.
//   play     plays these. It may come back at once: it never gets much more than what is heard now.
// `count` is 320 at most: 20 thousandths of a second.
// Each of the two runs on a thread of its own, while there is a talk. On a chip they never run at the same moment: many
// boards have one port for both.
void chrysty_hears(Chrysty *product, size_t (*listen)(int16_t *sound, size_t count, void *data), void *data);
void chrysty_speaks(Chrysty *product, void (*play)(const int16_t *sound, size_t count, void *data), void *data);
// 1 for a microphone that takes its own voice out of what it hears (a speakerphone, a board made for it): people can then
// speak over it, and the two functions run side by side. Without, it doesn't listen while it speaks.
void chrysty_interrupt(Chrysty *product, int may);
// Its face, or a light: called when it starts, and each time one of the two changes. `does`, what it does now: "idle",
// "listening", "thinking", "speaking". `feels`, how it feels while it speaks: "neutral", "happy", "laughing", "loving",
// "sad", "angry", "surprised", "confused", "sleepy", "winking".
void chrysty_face(Chrysty *product, void (*show)(const char *does, const char *feels, void *data), void *data);
// Its face on a screen: the one you design in the Studio. It blinks, looks around, and moves its mouth while it speaks.
// `wide` and `high`: the dots of the screen. `draw` puts rows of it there, `rows` of them from row `y`, all `wide` dots
// of each: 16 bits a dot, five for red, six for green, five for blue. Only rows that changed come. It runs on a thread of
// its own.
void chrysty_screen(Chrysty *product, int wide, int high, void (*draw)(const uint16_t *dots, int y, int rows, void *data), void *data);
// Its button. It listens, and they talk with it. Pressed while it speaks: it stops, and listens. Pressed while it listens:
// the talk is over. (In a terminal, Enter does the same.) Not from an interrupt: from loop(), or a thread of yours.
void chrysty_talk(Chrysty *product);

// Something it may tell by itself ("stuck"), and what it means. Send one with chrysty_happened: it says it out loud to
// whoever is talking with it.
void chrysty_tells(Chrysty *product, const char *name, const char *about);
// Stops it now. `why`: "stop" (someone pressed Stop), "line_lost" or "limit" (something took too long).
void chrysty_on_stop(Chrysty *product, void (*stop)(const char *why, void *data), void *data);

// A code from the Studio. `line`: the address that stands next to it ("http://192.168.1.20:4750"), or NULL. For the ones
// people buy: your device key, the same in each of them. Each one gets a key of its own with it, and a code for its
// owner.
void chrysty_code(Chrysty *product, const char *code, const char *line);
// A second product in the same program: a name of its own.
void chrysty_program(Chrysty *product, const char *name);
// Nobody has it yet: `show` gets its code. Put it on its screen, or let it say it: whoever adds it in your app with that
// code owns it. Called again with NULL once somebody does.
void chrysty_on_unclaimed(Chrysty *product, void (*show)(const char *code, void *data), void *data);
// Hears what Chrysty says about the connection (printed when you don't ask). NULL: silence.
void chrysty_log(Chrysty *product, void (*log)(const char *words, void *data), void *data);

// --- Start ---

// Connects, and stays connected until chrysty_close or Ctrl+C. The first time, it needs a code from the Studio: it asks for
// it in the terminal. (The Studio on this computer gives it one by itself.) 0, or 1 when it stopped for good (chrysty_why).
int chrysty_start(Chrysty *product);
// The same, and comes back at once: for a program with a loop of its own.
int chrysty_start_background(Chrysty *product);
// Stops what runs, and disconnects.
void chrysty_close(Chrysty *product);
void chrysty_free(Chrysty *product);
const char *chrysty_why(Chrysty *product);   // why it stopped for good, or ""
const char *chrysty_name(Chrysty *product);  // its name in the Studio, once connected
int chrysty_connected(Chrysty *product);

// --- While it runs ---

// A new value, right now, without waiting for the next look.
void chrysty_now(Chrysty *product, const char *name, double value);
void chrysty_now_text(Chrysty *product, const char *name, const char *value);
void chrysty_now_yes_no(Chrysty *product, const char *name, int value);
// Something happened. `details`: more about it, as JSON ("{\"where\": \"hallway\"}"), or NULL.
void chrysty_happened(Chrysty *product, const char *name, const char *details);
// It moves by itself, outside of what it was asked: it then stops when the connection is lost.
void chrysty_moving(Chrysty *product, int on);
// Its reset button: it is nobody's any more, and waits for its next owner with the same code. 1 when someone had it, 0
// when nobody did, -1 when it wasn't done (it says why).
int chrysty_reset(Chrysty *product);

// --- Inside your function ---

const char *chrysty_text(ChrystyCall *call, const char *arg);                     // "" when it wasn't given
double chrysty_number(ChrystyCall *call, const char *arg, double otherwise);
int chrysty_yes_no(ChrystyCall *call, const char *arg, int otherwise);
int chrysty_given(ChrystyCall *call, const char *arg);
// 1 when it must stop now: look at it while you work (someone pressed Stop, or the connection was lost).
int chrysty_stopping(ChrystyCall *call);
// What is told to the person ("arrived"). Without it: that it is done.
void chrysty_answer(ChrystyCall *call, const char *words);
// It didn't work, and why ("the lock is stuck").
void chrysty_failed(ChrystyCall *call, const char *why);
// In the function of chrysty_sees: the photo, the bytes of a JPEG, a PNG or a WebP. They are copied: free them at once.
void chrysty_photo(ChrystyCall *call, const void *bytes, size_t length);

// For the C++ words below, and for the ready-made program (../ready): `learn` gets what is wired to it, as it was said in
// the chat.
void chrysty_language(Chrysty *product, const char *language);
void chrysty_say(Chrysty *product, const char *words);
void chrysty_on_wires(Chrysty *product, void (*learn)(const char *wires, void *data), void *data);

#ifdef __cplusplus
}

#include <cmath>
#include <cstdio>
#include <functional>
#include <initializer_list>
#include <memory>
#include <string>
#include <type_traits>
#include <vector>
#if defined(ARDUINO)
#include <Arduino.h>
#endif
#if defined(__cpp_exceptions) || defined(__EXCEPTIONS) || defined(_CPPUNWIND)
#include <exception>
#define CHRYSTY_TRY try
#define CHRYSTY_CATCH(WHY)                 \
  catch (const std::exception& error) {    \
    const char* why = error.what();        \
    WHY;                                   \
  }                                        \
  catch (...) {                            \
    const char* why = "it went wrong";     \
    WHY;                                   \
  }
#else
#define CHRYSTY_TRY
#define CHRYSTY_CATCH(WHY)
#endif

namespace chrysty {

// Something your product was asked to do.
class Call {
 public:
  explicit Call(ChrystyCall* call) : call_(call) {}
  // "" when it wasn't given. A String in a sketch, a std::string elsewhere: call.text("way") == "open" compares the words.
#if defined(ARDUINO)
  String text(const char* arg) const { return chrysty_text(call_, arg); }
#else
  std::string text(const char* arg) const { return chrysty_text(call_, arg); }
#endif
  double number(const char* arg, double otherwise = 0) const { return chrysty_number(call_, arg, otherwise); }
  bool yes(const char* arg, bool otherwise = false) const { return chrysty_yes_no(call_, arg, otherwise) != 0; }
  bool given(const char* arg) const { return chrysty_given(call_, arg) != 0; }
  // True when it must stop now: look at it while you work.
  bool stopping() const { return chrysty_stopping(call_) != 0; }
  // What is told to the person ("arrived"). Returning it from your function does the same.
  void answer(const std::string& words) { chrysty_answer(call_, words.c_str()); }
  void answer(const char* words) { chrysty_answer(call_, words); }
#if defined(ARDUINO)
  void answer(const String& words) { chrysty_answer(call_, words.c_str()); }
#endif
  void answer(bool yes) { chrysty_answer(call_, yes ? "true" : "false"); }
  template <class N>
  typename std::enable_if<std::is_arithmetic<N>::value>::type answer(N number) {
    char digits[40];
    std::snprintf(digits, sizeof digits, "%.10g", static_cast<double>(number));
    chrysty_answer(call_, digits);
  }
  // It didn't work, and why. Throwing an exception does the same.
  void failed(const std::string& why) { chrysty_failed(call_, why.c_str()); }
  // What sees() gives: the photo's bytes.
  template <class Bytes>
  void photo(const Bytes& bytes) { chrysty_photo(call_, bytes.data(), bytes.size()); }

 private:
  ChrystyCall* call_;
};

// Your product. What it can do and what it reads: before start().
class Product {
 public:
  explicit Product(const std::string& about) : product_(chrysty_product(about.c_str())) {
    chrysty_language(product_, "cpp");
#if defined(ARDUINO)
    chrysty_language(product_, "arduino");
    chrysty_log(product_, [](const char* words, void*) { Serial.printf("chrysty: %s\n", words); }, nullptr);
#endif
  }
  ~Product() { chrysty_free(product_); }
  Product(const Product&) = delete;
  Product& operator=(const Product&) = delete;

  // More about something it can do: robot.can(...).risky().limit(120);
  class Can {
   public:
    Can& risky(bool yes = true) { chrysty_risky(product_, name_.c_str(), yes); return *this; }       // always asked first (false: never)
    Can& moves(bool yes = true) { chrysty_moves(product_, name_.c_str(), yes); return *this; }       // false: it may go on when the connection is lost
    Can& limit(int seconds) { chrysty_limit(product_, name_.c_str(), seconds); return *this; }       // the seconds it may take (30)

   private:
    friend class Product;
    Can(Chrysty* product, const std::string& name) : product_(product), name_(name) {}
    Chrysty* product_;
    std::string name_;
  };

  // Something it can do: its name, a sentence, what it needs, your function. What it needs: {"room"}, with its kind
  // {"room:text", "speed:number?"}, or one of a few values {"drink:espresso|latte|hot_water"}.
  template <class Run>
  Can can(const char* name, const char* about, std::initializer_list<const char*> args, Run run) {
    std::string needs;
    for (const char* arg : args) needs += (needs.empty() ? "" : ", ") + std::string(arg);
    runs_.emplace_back(new std::function<void(Call&)>([run](Call& call) mutable { finish(call, run, 0); }));
    chrysty_can(product_, name, about, needs.c_str(), &Product::work, runs_.back().get());
    return Can(product_, name);
  }
  template <class Run>
  Can can(const char* name, const char* about, Run run) { return can(name, about, {}, run); }

  // Something it knows: your function returns a number, true or false, or a text.
  template <class Look>
  Product& reads(const char* name, const char* about, Look look, double every = 2) {
    typedef typename std::decay<decltype(look())>::type Value;
    add(name, about, look, typename std::conditional<std::is_same<Value, bool>::value, YesNo, typename std::conditional<std::is_arithmetic<Value>::value, Number, Text>::type>::type());
    chrysty_every(product_, name, every);
    return *this;
  }

  // What its camera sees: your function returns a photo, the bytes of a JPEG, a PNG or a WebP, in a std::vector or a
  // std::string. It is asked for one only when an answer needs it ("what is this?"), also while something else runs,
  // and only that photo leaves your product.
  template <class Look>
  Product& sees(Look look) {
    runs_.emplace_back(new std::function<void(Call&)>([look](Call& call) mutable { call.photo(look()); }));
    chrysty_sees(product_, &Product::work, runs_.back().get());
    return *this;
  }

  // The camera of this computer (not on a chip).
  Product& sees() { chrysty_sees(product_, nullptr, nullptr); return *this; }

  // Its microphone and its loudspeaker: with both, people talk with it, each time your code calls talk(). With nothing:
  // those of this computer (not on a chip). Or your own functions: 16 bits, 16,000 samples a second, one channel.
  //   robot.hears([](int16_t* sound, size_t count) { return microphone.read(sound, count); });   how many it gave
  //   robot.speaks([](const int16_t* sound, size_t count) { loudspeaker.play(sound, count); });
  Product& hears() { chrysty_hears(product_, nullptr, nullptr); return *this; }
  // `interrupt`: true for a microphone that takes its own voice out of what it hears: people can then speak over it.
  template <class Listen>
  Product& hears(Listen listen, bool interrupt = false) {
    listens_ = [listen](int16_t* sound, size_t count) mutable { return static_cast<size_t>(listen(sound, count)); };
    chrysty_hears(product_, &Product::listen, this);
    chrysty_interrupt(product_, interrupt);
    return *this;
  }
  Product& speaks() { chrysty_speaks(product_, nullptr, nullptr); return *this; }
  template <class Play>
  Product& speaks(Play play) {
    plays_ = [play](const int16_t* sound, size_t count) mutable { play(sound, count); };
    chrysty_speaks(product_, &Product::play, this);
    return *this;
  }
  // Its face, or a light: called when it starts, and each time one of the two changes. `does`: idle, listening, thinking
  // or speaking. `feels`, while it speaks: neutral, happy, laughing, loving, sad, angry, surprised, confused, sleepy or
  // winking.
  template <class Show>
  Product& face(Show show) {
    face_ = [show](const char* does, const char* feels) mutable { show(does, feels); };
    chrysty_face(product_, &Product::showFace, this);
    return *this;
  }
  // Its face on a screen: the one you design in the Studio. It blinks, and moves its mouth while it speaks. The dots of
  // the screen, and your function that puts rows of them there, 16 bits a dot:
  //   robot.face(240, 240, [](const uint16_t* dots, int y, int rows) { screen.pushImage(0, y, 240, rows, dots); });
  // With M5GFX, LovyanGFX or TFT_eSPI, call screen.setSwapBytes(true) once before: else its colors are wrong.
  template <class Draw>
  Product& face(int wide, int high, Draw draw) {
    draws_ = [draw](const uint16_t* dots, int y, int rows) mutable { draw(dots, y, rows); };
    chrysty_screen(product_, wide, high, &Product::drawFace, this);
    return *this;
  }
  // Its button. It listens, and they talk with it. Pressed while it speaks: it stops, and listens. Pressed while it
  // listens: the talk is over. Not from an interrupt: from loop(), or a thread of yours.
  void talk() { chrysty_talk(product_); }

  // Something it may tell by itself ("stuck"), and what it means. Send one with happened(): it says it out loud to
  // whoever is talking with it.
  Product& tells(const char* name, const char* about) { chrysty_tells(product_, name, about); return *this; }
  // Stops it now. Your function may take the reason: "stop", "line_lost" or "limit".
  template <class Stop>
  auto onStop(Stop stop) -> decltype(stop(""), *this) {
    stops_.emplace_back(new std::function<void(const char*)>(stop));
    chrysty_on_stop(product_, [](const char* why, void* data) { (*static_cast<std::function<void(const char*)>*>(data))(why); }, stops_.back().get());
    return *this;
  }
  template <class Stop>
  auto onStop(Stop stop) -> decltype(stop(), *this) {
    return onStop([stop](const char*) mutable { stop(); });
  }

  // Nobody has it yet: your function gets its code, to show or to say. Whoever adds it in your app with that code owns
  // it. Called again with "" once somebody does.
  Product& onUnclaimed(std::function<void(const std::string& code)> show) {
    shows_.emplace_back(new std::function<void(const std::string&)>(show));
    chrysty_on_unclaimed(product_, [](const char* code, void* data) { (*static_cast<std::function<void(const std::string&)>*>(data))(code ? code : ""); }, shows_.back().get());
    return *this;
  }

  // A code from the Studio (and the address, when one stands next to it). For the ones people buy: your device key, the
  // same in each of them.
  Product& code(const std::string& code, const std::string& line = "") { chrysty_code(product_, code.c_str(), line.empty() ? nullptr : line.c_str()); return *this; }
  // Hears what Chrysty says about the connection (printed when you don't ask); nullptr: silence.
  Product& log(std::function<void(const std::string&)> log) {
    log_.swap(log);
    chrysty_log(product_, log_ ? [](const char* words, void* data) { static_cast<Product*>(data)->log_(words); } : static_cast<void (*)(const char*, void*)>(nullptr), this);
    return *this;
  }
  // A second product in the same program: a name of its own.
  Product& program(const std::string& name) { chrysty_program(product_, name.c_str()); return *this; }

  // Connects, and stays connected until close() or Ctrl+C. False when it stopped for good (why()).
  // In a sketch it comes back at once: loop() is yours.
#if defined(ARDUINO)
  bool start() { return startInBackground(); }
#else
  bool start() { return chrysty_start(product_) == 0; }
#endif
  // The same, and comes back at once: for a program with a loop of its own.
  bool startInBackground() { return chrysty_start_background(product_) == 0; }
  void close() { chrysty_close(product_); }
  bool connected() const { return chrysty_connected(product_) != 0; }
  std::string name() const { return chrysty_name(product_); }
  std::string why() const { return chrysty_why(product_); }

  // A new value, right now.
  void now(const char* name, bool value) { chrysty_now_yes_no(product_, name, value); }
  void now(const char* name, const char* value) { chrysty_now_text(product_, name, value); }
  void now(const char* name, const std::string& value) { chrysty_now_text(product_, name, value.c_str()); }
#if defined(ARDUINO)
  void now(const char* name, const String& value) { chrysty_now_text(product_, name, value.c_str()); }
#endif
  template <class N>
  typename std::enable_if<std::is_arithmetic<N>::value>::type now(const char* name, N value) { chrysty_now(product_, name, static_cast<double>(value)); }
  // Something happened. `details`: more about it, as JSON.
  void happened(const char* name, const std::string& details = "") { chrysty_happened(product_, name, details.empty() ? nullptr : details.c_str()); }
  void moving(bool on = true) { chrysty_moving(product_, on); }
  // Its reset button: it is nobody's any more, and waits for its next owner with the same code. False when it wasn't
  // done (it says why).
  bool reset() { return chrysty_reset(product_) >= 0; }

  // The same product, for the C functions.
  Chrysty* c() { return product_; }

 private:
  struct Number {};
  struct Text {};
  struct YesNo {};
  struct Looks {
    Chrysty* product;
    std::string name, text, trouble;
    std::function<double()> number;
    std::function<std::string()> words;
    void went(const char* why) {  // said once, and it is asked again
      if (trouble != why) chrysty_say(product, ("reads \"" + name + "\": " + why).c_str());
      trouble = why;
    }
  };

  // Your function may take the call or not, and return what is told or not.
  template <class Run>
  static auto ask(Run& run, Call& call, int) -> decltype(run(call)) { return run(call); }
  template <class Run>
  static auto ask(Run& run, Call&, long) -> decltype(run()) { return run(); }
  template <class Run>
  static auto finish(Call& call, Run& run, int) -> typename std::enable_if<std::is_void<decltype(ask(run, call, 0))>::value>::type { ask(run, call, 0); }
  template <class Run>
  static auto finish(Call& call, Run& run, long) -> typename std::enable_if<!std::is_void<decltype(ask(run, call, 0))>::value>::type { call.answer(ask(run, call, 0)); }

  static void work(ChrystyCall* asked, void* data) {
    Call call(asked);
    CHRYSTY_TRY { (*static_cast<std::function<void(Call&)>*>(data))(call); }
    CHRYSTY_CATCH(call.failed(why))
  }
  static double number(void* data) {
    Looks* looks = static_cast<Looks*>(data);
    CHRYSTY_TRY {
      double value = looks->number();
      looks->trouble.clear();
      return value;
    }
    CHRYSTY_CATCH(looks->went(why))
    return NAN;
  }
  static const char* words(void* data) {
    Looks* looks = static_cast<Looks*>(data);
    CHRYSTY_TRY {
      looks->text = looks->words();
      looks->trouble.clear();
      return looks->text.c_str();
    }
    CHRYSTY_CATCH(looks->went(why))
    return nullptr;
  }
  static int yesNo(void* data) {
    double value = number(data);
    return std::isnan(value) ? -1 : value != 0;
  }
  static size_t listen(int16_t* sound, size_t count, void* data) {
    CHRYSTY_TRY { return static_cast<Product*>(data)->listens_(sound, count); }
    CHRYSTY_CATCH(chrysty_say(static_cast<Product*>(data)->product_, (std::string("hears: ") + why).c_str()))
    return 0;
  }
  static void play(const int16_t* sound, size_t count, void* data) {
    CHRYSTY_TRY { static_cast<Product*>(data)->plays_(sound, count); }
    CHRYSTY_CATCH(chrysty_say(static_cast<Product*>(data)->product_, (std::string("speaks: ") + why).c_str()))
  }
  static void showFace(const char* does, const char* feels, void* data) {
    CHRYSTY_TRY { static_cast<Product*>(data)->face_(does, feels); }
    CHRYSTY_CATCH(chrysty_say(static_cast<Product*>(data)->product_, (std::string("face: ") + why).c_str()))
  }
  static void drawFace(const uint16_t* dots, int y, int rows, void* data) {
    CHRYSTY_TRY { static_cast<Product*>(data)->draws_(dots, y, rows); }
    CHRYSTY_CATCH(chrysty_say(static_cast<Product*>(data)->product_, (std::string("face: ") + why).c_str()))
  }
  template <class Words>
  static std::string plain(const Words& words) { return std::string(words); }
#if defined(ARDUINO)
  static std::string plain(const String& words) { return std::string(words.c_str()); }
#endif
  Looks* keep(const char* name) {
    looks_.emplace_back(new Looks());
    looks_.back()->product = product_;
    looks_.back()->name = name;
    return looks_.back().get();
  }
  template <class Look>
  void add(const char* name, const char* about, Look look, Number) {
    Looks* looks = keep(name);
    looks->number = [look]() mutable { return static_cast<double>(look()); };
    chrysty_reads(product_, name, about, &Product::number, looks);
  }
  template <class Look>
  void add(const char* name, const char* about, Look look, YesNo) {
    Looks* looks = keep(name);
    looks->number = [look]() mutable { return look() ? 1.0 : 0.0; };
    chrysty_reads_yes_no(product_, name, about, &Product::yesNo, looks);
  }
  template <class Look>
  void add(const char* name, const char* about, Look look, Text) {
    Looks* looks = keep(name);
    looks->words = [look]() mutable { return plain(look()); };
    chrysty_reads_text(product_, name, about, &Product::words, looks);
  }

  Chrysty* product_;
  std::vector<std::unique_ptr<std::function<void(Call&)>>> runs_;
  std::vector<std::unique_ptr<std::function<void(const char*)>>> stops_;
  std::vector<std::unique_ptr<std::function<void(const std::string&)>>> shows_;
  std::vector<std::unique_ptr<Looks>> looks_;
  std::function<void(const std::string&)> log_;
  std::function<size_t(int16_t*, size_t)> listens_;
  std::function<void(const int16_t*, size_t)> plays_;
  std::function<void(const char*, const char*)> face_;
  std::function<void(const uint16_t*, int, int)> draws_;
};

}  // namespace chrysty

#undef CHRYSTY_TRY
#undef CHRYSTY_CATCH
#endif  // __cplusplus
#endif  // CHRYSTY_H
