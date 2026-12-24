import { redirect } from "next/navigation";

// L'écran principal de la maquette est « Collecter ».
export default function HomePage() {
  redirect("/collecter");
}
