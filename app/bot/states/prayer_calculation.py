from aiogram.fsm.state import State, StatesGroup

class PrayerCalculationStates(StatesGroup):
    """Обновленные состояния расчета намазов"""
    
    # Общие состояния
    choosing_method = State()
    manual_input_count = State()
    
    # === МУЖСКИЕ СОСТОЯНИЯ ===
    
    # Метод 1: Знаю дату совершеннолетия
    male_maturity_date_input = State()
    male_prayer_start_date_input = State()
    
    # Метод 2: Научиться считать сам
    male_learning_remember_maturity = State()
    male_learning_know_prayer_start = State() 
    male_learning_had_breaks = State()
    male_learning_final_count_input = State()
    
    # Подробный расчёт по датам. Роды и выкидыши проходят общие шаги.
    female_maturity_date_input = State()
    female_prayer_start_date_input = State()
    female_method = State()
    female_cycle_input = State()
    female_events = State()
    female_formed = State()
    female_conception = State()
    female_event_date = State()
    female_nifas = State()
    female_resume = State()
    female_cycle_after = State()
    female_menopause_date_input = State()
    female_on_time = State()
    calculation_confirmation = State()

    # Ручной ввод по каждому намазу
    manual_input_individual = State()
    manual_input_fajr = State()
    manual_input_zuhr = State()
    manual_input_asr = State()
    manual_input_maghrib = State()
    manual_input_isha = State()
    manual_input_witr = State()
    manual_input_zuhr_safar = State()
    manual_input_asr_safar = State()
    manual_input_isha_safar = State()