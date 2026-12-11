"""Terminal chat:  python src/main.py   (web UI:  streamlit run app.py)"""
import sys
from service import Assistant, load_resources

HELP = "Commands: /login  /logout  /new  exit"


def login(bot):
    if bot.locked:
        return print("Too many failed attempts.")
    emp_id = input("Employee ID (Enter to skip): ").strip()
    if emp_id:
        print("Verified." if bot.login(emp_id, input("Full name: ")) else "ID and name do not match.")


def show(bot, reply):
    while reply.pending:
        for d in reply.pending:
            print(f"\n--- Ticket preview ---\n{d['category']} | {d['priority']}\n{d['problem_description']}")
        answer = input("Save? (y/n): ").strip().lower()
        reply = bot.decide(answer in {"y", "yes", "نعم", "اه", "ايوه", "أيوه"})
    print(f"Assistant: {reply.text}")
    print(f"  [tools: {', '.join(reply.tools) or 'none'} | {reply.seconds:.1f} s | {reply.tokens} tokens]")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    print("Loading... (the first run downloads a ~70 MB model)")
    bot = Assistant(*load_resources())
    print(f"Horizon Assistant\n{HELP}")
    login(bot)
    while True:
        try:
            q = input("\nYou: ").strip()
            if q == "exit":
                break
            elif q == "/login":
                login(bot)
            elif q == "/logout":
                bot.logout()
            elif q == "/new":
                bot.new_chat()
            elif q.startswith("/"):
                print(HELP)
            elif q:
                show(bot, bot.ask(q))
        except (EOFError, KeyboardInterrupt):
            break
        except Exception as e:
            print(f"Something went wrong ({type(e).__name__}: {e})")
            bot.new_chat()


if __name__ == "__main__":
    main()