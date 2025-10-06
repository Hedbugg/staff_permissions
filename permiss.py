import logging
import os
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes, MessageHandler, filters
from supabase import create_client, Client

# --- Logging ---
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

# --- Supabase connection ---
def get_supabase_client():
    supabase_url = "https://zkzzltzylbjoqvqfcdti.supabase.co"
    supabase_key = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InprenpsdHp5bGJqb3F2cWZjZHRpIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NTk3MzYyMzEsImV4cCI6MjA3NTMxMjIzMX0.J-gwaFwtdQol61_oOBHYwW21VFHVqG1KVeaZ1LcYPZQ"  # Replace with your actual anon key from Settings > API
    return create_client(supabase_url, supabase_key)

# --- Start command ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("➕ Record Permission", callback_data="record")],
        [InlineKeyboardButton("📊 Show All Records", callback_data="summary")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("Welcome! Choose an option:", reply_markup=reply_markup)

# --- Button handler ---
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    supabase = get_supabase_client()

    # Step 1: User clicks "Record Permission"
    if query.data == "record":
        try:
            # Debug: Test connection first
            print("Fetching staff list...")
            
            # Get staff list from Supabase
            response = supabase.table("staff").select("id, staff_name").execute()
            staff_list = response.data
            
            print(f"Found {len(staff_list)} staff members")
            
            if not staff_list:
                await query.message.reply_text("❌ No staff members found in database")
                return

            keyboard = [[InlineKeyboardButton(staff["staff_name"], callback_data=f"staff_{staff['id']}")] for staff in staff_list]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.message.reply_text("Select staff:", reply_markup=reply_markup)
            
        except Exception as e:
            logging.error(f"Error fetching staff: {e}")
            print(f"Detailed error: {e}")
            await query.message.reply_text("❌ Error fetching staff list. Check console for details.")

    # Step 2: User selects a staff member
    elif query.data.startswith("staff_"):
        staff_id = int(query.data.split("_")[1])
        context.user_data["staff_id"] = staff_id

        # Generate date options
        date_options = []
        today = datetime.today().date()
        for i in range(-1, 6):
            date_obj = today + timedelta(days=i)
            label = date_obj.strftime("%Y-%m-%d")
            date_options.append(InlineKeyboardButton(label, callback_data=f"date_{label}"))

        keyboard = [date_options[i:i + 2] for i in range(0, len(date_options), 2)]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await query.message.reply_text("Select a date:", reply_markup=reply_markup)

    # Step 3: User selects a date
    elif query.data.startswith("date_"):
        date_str = query.data.split("_")[1]
        staff_id = context.user_data.get("staff_id")

        if staff_id:
            try:
                permission_date = datetime.strptime(date_str, "%Y-%m-%d").date()

                # Insert into Supabase
                response = supabase.table("staff_permissions").insert({
                    "staff_id": staff_id,
                    "permission_date": permission_date.isoformat()
                }).execute()

                await query.message.reply_text(f"✅ Permission recorded for staff ID {staff_id} on {permission_date}")
                context.user_data.clear()
            except Exception as e:
                logging.error(f"Error inserting permission: {e}")
                await query.message.reply_text("❌ Error recording permission")
        else:
            await query.message.reply_text("❌ Staff not found in session. Please restart.")

    # Show all records
    elif query.data == "summary":
        try:
            print("Fetching summary...")
            
            # Get all permissions with staff names
            response = supabase.table("staff_permissions")\
                .select("staff_id, permission_date, staff(staff_name)")\
                .order("staff_id")\
                .order("permission_date")\
                .execute()

            rows = response.data
            print(f"Found {len(rows)} permission records")

            if rows:
                msg = "📊 All Permission Records:\n"
                current_staff = None
                
                for row in rows:
                    staff_name = row["staff"]["staff_name"]
                    perm_date = row["permission_date"]
                    
                    if staff_name != current_staff:
                        msg += f"\n👤 {staff_name}:\n"
                        current_staff = staff_name
                    msg += f"   - {perm_date}\n"
            else:
                msg = "No permission records found."

            await query.message.reply_text(msg)
        except Exception as e:
            logging.error(f"Error fetching summary: {e}")
            print(f"Summary error: {e}")
            await query.message.reply_text("❌ Error fetching records")

# --- Handle text messages ---
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Please use the menu buttons to proceed.")

# --- Main ---
def main():
    TOKEN = "8427175564:AAFejl6FyFROWfeYcLTel0uzj9cXN3parNI"
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("Bot running with Supabase...")
    app.run_polling()

if __name__ == "__main__":
    main()