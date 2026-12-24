VM = '''package com.example.app.ui.login

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope

class LoginViewModel(private val repo: AuthRepository) : ViewModel() {
    private val _isLoading = MutableStateFlow(false)
    val isLoading: StateFlow<Boolean> = _isLoading
    var loginCount: Int = 0
    val errorMessage = MutableLiveData<String?>(null)
    private val items = mutableListOf<String>()

    init {
        println("created")
    }

    fun validate(email: String, password: String): Boolean {
        if (email.isEmpty() || password.length < 6) {
            return false
        }
        return true
    }

    fun login(email: String, password: String) {
        viewModelScope.launch {
            _isLoading.value = true
            val result = repo.login(email, password)
            if (result != null) {
                loginCount++
                println("User $email logged in ${loginCount}")
            } else {
                errorMessage.value = "Invalid credentials"
            }
            _isLoading.value = false
        }
    }

    fun label(code: Int): String {
        return when (code) {
            1 -> "one"
            2, 3 -> "few"
            in 4..9 -> "many"
            else -> {
                "lots"
            }
        }
    }

    fun total(list: List<Int>): Int = list.sum()

    override fun onCleared() {
        println("bye")
    }
}
'''
ACT = '''package com.example.app

import android.os.Bundle

class MainActivity : AppCompatActivity() {
    private var counter: Int = 0

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)
        for (i in 0 until 3) {
            counter += i
        }
        try {
            risky()
        } catch (e: Exception) {
            Toast.makeText(this, "oops", Toast.LENGTH_SHORT).show()
        }
    }

    private fun risky() {
        val names: List<String> = listOf("a", "b")
        names.forEach { println(it) }
    }
}
'''
