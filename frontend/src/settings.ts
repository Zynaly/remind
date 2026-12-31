export interface AppSettings {
  household_size: number; timezone: string; notifications_enabled: boolean; notification_time: string;
  recipients: string[]; template_name: string; template_language: string; gemini_enabled: boolean; gemini_model: string;
  instructions: string; preferred_dishes: string[]; excluded_ingredients: string[]; daily_budget_pkr: number;
}
export interface SettingsData {
  settings: AppSettings;
  integrations: {
    gemini: boolean; gemini_model: string; gemini_source: string; gemini_key_hint: string;
    whatsapp_send: boolean; whatsapp_webhook: boolean; email_sender: string;
  };
}
