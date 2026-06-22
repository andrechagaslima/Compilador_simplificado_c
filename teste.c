int x = 0;
int x = 5;            // erro: redeclaração no mesmo escopo

y = x + 1;            // erro: 'y' não declarada

float f = 2.5;
int n = f;            // aviso: (float -> int)

int m = "texto";      // erro: tipos incompatíveis (string -> int)

{
    int interno = 10;
    x = interno + 1;  
}
interno = 2;          // erro: 'interno' fora do escopo do bloco

for (int i = 0; i < 3; i = i + 1) {
    x = x + i;        
}
i = 5;                // erro: 'i' fora do escopo do for
