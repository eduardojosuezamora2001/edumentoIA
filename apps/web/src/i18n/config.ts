import i18n from "i18next"
import { initReactI18next } from "react-i18next"

import en from "./locales/en/common.json"
import esCR from "./locales/es-CR/common.json"
import academicEn from "./locales/en/academic.json"
import academicEsCR from "./locales/es-CR/academic.json"
import classroomEn from "./locales/en/classroom.json"
import classroomEsCR from "./locales/es-CR/classroom.json"
import curriculumEn from "./locales/en/curriculum.json"
import curriculumEsCR from "./locales/es-CR/curriculum.json"
import studentsEn from "./locales/en/students.json"
import studentsEsCR from "./locales/es-CR/students.json"
import attendanceEn from "./locales/en/attendance.json"
import attendanceEsCR from "./locales/es-CR/attendance.json"
import gradebookEn from "./locales/en/gradebook.json"
import gradebookEsCR from "./locales/es-CR/gradebook.json"
import insightsEn from "./locales/en/insights.json"
import insightsEsCR from "./locales/es-CR/insights.json"

const storedLanguage = localStorage.getItem("language")
const initialLanguage = storedLanguage === "en" || storedLanguage === "es-CR"
  ? storedLanguage
  : "es-CR"

void i18n.use(initReactI18next).init({
  resources: { "es-CR": { common: esCR, academic: academicEsCR, classroom: classroomEsCR, curriculum: curriculumEsCR, students: studentsEsCR, attendance: attendanceEsCR, gradebook: gradebookEsCR, insights: insightsEsCR }, en: { common: en, academic: academicEn, classroom: classroomEn, curriculum: curriculumEn, students: studentsEn, attendance: attendanceEn, gradebook: gradebookEn, insights: insightsEn } },
  lng: initialLanguage,
  fallbackLng: "es-CR",
  defaultNS: "common",
  interpolation: { escapeValue: false },
})

document.documentElement.lang = initialLanguage
i18n.on("languageChanged", (language) => {
  document.documentElement.lang = language
  localStorage.setItem("language", language)
})

export default i18n
