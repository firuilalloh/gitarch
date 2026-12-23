import { createApp } from 'vue'
import './styles/tokens.css'
import './styles/studio.css'
import router from './router'
import App from './App.vue'

const app = createApp(App)
app.use(router)
app.mount('#app')
